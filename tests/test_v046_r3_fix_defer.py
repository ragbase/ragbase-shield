"""Round 3, review fixes of group "defer": M04, M08, M16, M17, N05, N09, N19 and the mixed-language texts of P07 and
M11 (``engine/masker.py``, ``service.py``, ``engine/en_cross_guard.py``, the ``--model`` help of ``cli.py``).

No model is loaded: a fake English set and a fake merge stand in for the models. Every name, firm, street and
number here is invented (.example domains, 99 ranges). The stored outputs of the mixed texts were made with Shield
0.4.4 (the public commit 106a092, Rapide) by ``p07_outputs`` below, unchanged.
"""
from __future__ import annotations

import importlib
import logging
import random

import pytest

from ragbase_shield import cli, service
from ragbase_shield.engine import Masker, MemoryStore
from ragbase_shield.engine import en_cross_guard as cg
from ragbase_shield.engine import locale as lc
from ragbase_shield.engine import masker as mk
from ragbase_shield.engine import merge as mg
from ragbase_shield.engine import ner_en as ne
from ragbase_shield.engine.types import Span

normalize = importlib.import_module("ragbase_shield.engine.normalize")  # the module (the package exports a function)

KU = ("knowledgator", "urchade")


# ---------------------------------------------------------------------------
# Helpers: a fake English set, a fake merge
# ---------------------------------------------------------------------------

class _FakeSet:
    """Stands in for the loaded English set: fixed finds ``(surface, nth, kind, score, votes)``, or an error."""

    name = "en:fake"

    def __init__(self, finds=(), error: bool = False):
        self.finds = list(finds)
        self.error = error
        self.calls: list[str] = []

    def run(self, text):
        self.calls.append(text)
        if self.error:
            raise RuntimeError("the model call failed")
        out = []
        for surface, nth, kind, score, votes in self.finds:
            s = _nth(text, surface, nth)
            out.append(ne.EnSpan(s, s + len(surface), kind, "fake:" + kind.lower(), score, frozenset(votes)))
        out.sort(key=lambda f: (f.start, f.end))
        return out


def _nth(text: str, needle: str, nth: int = 0) -> int:
    i = -1
    for _ in range(nth + 1):
        i = text.index(needle, i + 1)
    return i


@pytest.fixture
def fake_set(monkeypatch):
    def install(finds=(), error: bool = False) -> _FakeSet:
        ens = _FakeSet(finds, error)
        monkeypatch.setattr(ne, "installed", lambda: True)
        monkeypatch.setattr(ne, "load_ensemble", lambda: ens)
        return ens

    return install


@pytest.fixture
def fake_merge(monkeypatch, fake_set):
    """The English path of the masker with a merge that returns fixed spans ``(surface, nth, kind, origin)``. The
    detector and rule candidates that the masker passed to the merge are kept in ``seen``."""

    def install(merged) -> dict:
        fake_set([])
        ens = _FakeSet()
        ens.run = lambda text: [ne.EnSpan(0, 1, "PERSON", "fake:person", 0.5, frozenset())]
        monkeypatch.setattr(ne, "load_ensemble", lambda: ens)
        seen: dict = {}

        def merge_ner(text, spans, rules, regex, protected, **kw):
            seen["rules"], seen["regex"] = list(rules), list(regex)
            out = []
            for surface, nth, kind, origin in merged:
                s = _nth(text, surface, nth)
                out.append(mg.MergedSpan(s, s + len(surface), kind, "fake", 0.9, origin,
                                         ("vote",) if origin == "ner" else ()))
            return out

        monkeypatch.setattr(mg, "merge_ner", merge_ner)
        monkeypatch.setattr(mg, "watch_ner", lambda *a, **k: [])
        return seen

    return install


def _en_masker() -> Masker:
    return Masker(MemoryStore(locale="en"), locale="en", language="en")


# ---------------------------------------------------------------------------
# M04: a name pair is dropped only when a kept model find covers it whole
# ---------------------------------------------------------------------------

PAIR_TEXT = "Ysolde Brennick called about the invoice yesterday and asked for a new copy of it."


@pytest.mark.parametrize("part", ["Brennick", "Ysolde"])
def test_m04_a_model_find_on_one_word_of_a_name_pair_keeps_the_whole_name_masked(fake_set, part):
    # the model read one word of the name only: 8be913f dropped the pair, and the other word stayed readable
    fake_set([(part, 0, "PERSON", 0.95, KU)])
    r = _en_masker().mask(PAIR_TEXT)
    assert "Ysolde" not in r.text and "Brennick" not in r.text, r.text
    assert r.text.endswith("called about the invoice yesterday and asked for a new copy of it.")


def test_m04_a_model_find_that_a_filter_removed_no_longer_hides_the_pair(fake_set):
    # the model find covers one word of the pair and is a defined term of the text: with the pair dropped before
    # the last filter of the model finds, the first name stayed readable
    text = ('This agreement is made with Ysolde Brennick (the "Brennick"). Brennick shall pay the fee on the due '
            'date, and Brennick shall keep the records.')
    fake_set([("Brennick", 0, "PERSON", 0.95, KU)])
    r = _en_masker().mask(text)
    assert "Ysolde" not in r.text and "Brennick" not in r.text, r.text
    assert "shall pay the fee on the due date" in r.text


def test_m04_controls_a_whole_cover_and_no_model_find(fake_set):
    fake_set([("Ysolde Brennick", 0, "PERSON", 0.95, KU)])
    whole = _en_masker().mask(PAIR_TEXT)
    assert "Ysolde" not in whole.text and "Brennick" not in whole.text
    assert [s.kind for s in whole.spans] == ["PERSON"]  # one mask: the pair yields to the model find that covers it
    fake_set([])
    alone = _en_masker().mask(PAIR_TEXT)
    assert alone.text == whole.text


def test_m04_m17_uncovered_pairs_equal_the_plain_scan():
    # the sorted pass gives the same pairs as one scan of the model finds per pair
    rng = random.Random(46)
    for _ in range(200):
        pairs = [mk._Cand(s, s + rng.randint(1, 12), "PERSON", "rule", 1, rule="short_pair")
                 for s in (rng.randint(0, 80) for _ in range(rng.randint(0, 6)))]
        finds = [mk._Cand(s, s + rng.randint(1, 20), "PERSON", "ner", 1)
                 for s in (rng.randint(0, 80) for _ in range(rng.randint(0, 6)))]
        plain = [p for p in pairs if not any(n.start <= p.start and p.end <= n.end for n in finds)]
        assert Masker._en_uncovered_pairs(pairs, finds) == plain


# ---------------------------------------------------------------------------
# N09: the widened address, two detector spans, the surname set
# ---------------------------------------------------------------------------

def test_n09_a_statutory_instrument_number_is_never_made_part_of_an_address(fake_merge):
    text = ("The claimant lives at 12 Example Road, Osterby, SI 2016/1024 applies to the lease of the shop, as the "
            "judge said.")
    seen = fake_merge([("12 Example Road, Osterby, SI 2016/1024", 0, "ADDRESS", "extend")])
    r = _en_masker().mask(text)
    assert [text[c.start:c.end] for c in seen["regex"] if c.kind == "ADDRESS"] == ["12 Example Road, Osterby"]
    assert "SI 2016/1024 applies to the lease" in r.text, r.text
    assert "Example Road" not in r.text


def test_n09_control_address_words_still_widen_the_detector_address(fake_merge):
    text = "The claimant lives at 12 Example Road, Osterby, Vellmoor and works from home, as the judge said."
    fake_merge([("12 Example Road, Osterby, Vellmoor", 0, "ADDRESS", "extend")])
    r = _en_masker().mask(text)
    assert "Vellmoor" not in r.text and "Example Road" not in r.text, r.text
    assert r.text.endswith("and works from home, as the judge said.")


def test_n09_a_code_is_never_made_part_of_an_address():
    text = "Send it to 12 Example Road, Osterby PERSON_A today."
    s = text.index("12 Example")
    road = mk._Cand(s, text.index(" PERSON_A"), "ADDRESS", "regex", 5)
    ext = mg.MergedSpan(s, text.index(" today"), "ADDRESS", "fake", 0.9, "extend", ())
    _en_masker()._en_widen_addresses(text, [ext], [road])
    assert text[road.start:road.end] == "12 Example Road, Osterby"


def test_n09_two_detector_addresses_in_one_model_address_keep_two_ranges(fake_merge):
    text = "The office moved from 12 Example Road, Osterby, 14 Example Road in June, and the staff were told by letter."
    whole = "12 Example Road, Osterby, 14 Example Road"
    seen = fake_merge([(whole, 0, "ADDRESS", "extend")])
    r = _en_masker().mask(text)
    addresses = [(c.start, c.end) for c in seen["regex"] if c.kind == "ADDRESS"]
    assert len(addresses) == 2 and len(set(addresses)) == 2, addresses  # 8be913f: the same range twice
    assert text[addresses[0][0]:addresses[0][1]] == whole
    assert "Example Road" not in r.text and "Osterby" not in r.text
    assert [text[s.start:s.end] for s in r.spans if s.kind == "ADDRESS"] == [whole]


def test_n09_the_surname_set_holds_the_rule_names_that_came_back(fake_merge, monkeypatch):
    # the rules read "Daniel Holder"; a model address replaced the name, then no address holds it: the name comes
    # back, and its surname must be in the set that the last filter of the model finds reads
    text = ('Mr Daniel Holder signed the note as holder of record (the "Holder"). Later Holder left the meeting. '
            'We wrote to Holder again.')
    fake_merge([("Daniel Holder", 0, "PERSON", "supersede"), ("Holder", 2, "PERSON", "ner")])
    seen_by_filter = []
    real = Masker._en_contract_word

    def contract_word(self, text_, c, terms):
        if c.source == "ner":
            seen_by_filter.append((text_[c.start:c.end], set(terms.surnames)))
        return real(self, text_, c, terms)

    monkeypatch.setattr(Masker, "_en_contract_word", contract_word)
    r = _en_masker().mask(text)
    assert seen_by_filter and seen_by_filter[0][0] == "Holder"
    assert "holder" in seen_by_filter[0][1], seen_by_filter  # 8be913f: the set was built before the name came back
    assert "Daniel" not in r.text and "Later Holder" not in r.text


# ---------------------------------------------------------------------------
# N05: a failed model call is visible
# ---------------------------------------------------------------------------

def test_n05_a_failed_model_call_is_said_on_the_result_and_logged(fake_set, caplog):
    fake_set(error=True)
    before = mk.ner_failed_calls()
    with caplog.at_level(logging.WARNING):
        r = _en_masker().mask(PAIR_TEXT)
    assert r.ner == mk.NER_FAILED == "failed: rules only"
    assert mk.ner_failed_calls() == before + 1
    assert "failed" in caplog.text and "rules only" in caplog.text
    assert "Ysolde" not in caplog.text  # the warning never holds text
    assert "Ysolde" not in r.text and "Brennick" not in r.text  # the rules still ran


def test_n05_a_failed_merge_and_a_failed_plugged_model_are_said_too(fake_set, monkeypatch):
    fake_set([("Brennick", 0, "PERSON", 0.95, KU)])

    def broken(*a, **k):
        raise ValueError("merge")

    monkeypatch.setattr(mg, "merge_ner", broken)
    assert _en_masker().mask(PAIR_TEXT).ner == mk.NER_FAILED

    def plugged(text):
        raise RuntimeError("plugged")

    m = Masker(MemoryStore(locale="en"), locale="en", language="en", ner=plugged)
    assert m.mask(PAIR_TEXT).ner == mk.NER_FAILED


def test_n05_the_flag_is_per_call_and_nothing_changes_without_an_error(fake_set):
    ens = fake_set(error=True)
    m = _en_masker()
    assert m.mask(PAIR_TEXT).ner == mk.NER_FAILED
    ens.error = False
    before = mk.ner_failed_calls()
    ok = m.mask(PAIR_TEXT)
    assert ok.ner == "en:fake" and mk.ner_failed_calls() == before
    rules = Masker(MemoryStore(locale="en"), locale="en", language="en", use_ner=False).mask(PAIR_TEXT)
    assert rules.ner == ""


def test_n05_the_service_shows_the_failure(fake_set, svc_en):
    fake_set(error=True)  # before the dossier: its masker is made with the set installed
    mine = svc_en("mine", people=["Ysolde Okonedo"])
    before = service.default().status()["ner"]["failed_calls"]
    out = service.mask_text(PAIR_TEXT, mine)
    assert out["ner"] == mk.NER_FAILED and "Brennick" not in out["masked"]
    assert service.default().status()["ner"]["failed_calls"] == before + 1


def test_n05_no_key_on_the_service_answer_without_an_error(svc_en):
    mine = svc_en("mine", people=["Ysolde Okonedo"])
    out = service.mask_text(PAIR_TEXT, mine)
    assert sorted(out) == ["canary", "counts", "found", "masked", "mode"]


# ---------------------------------------------------------------------------
# N19: English text is read by the English set, whatever multilingual model is chosen
# ---------------------------------------------------------------------------

def test_n19_english_text_uses_the_english_set_whatever_the_model_choice(fake_set):
    ens = fake_set([("Ysolde Brennick", 0, "PERSON", 0.95, KU)])
    for choice in ("auto", "fastino", "urchade"):
        m = Masker(MemoryStore(locale="en"), locale="en", language="en", ner_model=choice)
        assert m.mask(PAIR_TEXT).ner == "en:fake"
    assert len(ens.calls) == 3


def test_n19_the_model_help_says_who_reads_english_text():
    text = " ".join(_ner_help().split())
    assert "Un texte anglais est lu par le jeu anglais" in text
    assert "English text is read by the English model set when it is installed" in text
    assert "RAGBASE_SHIELD_NER_MODEL" in text


def _ner_help() -> str:
    parser = cli.build_parser()
    for action in parser._actions:
        choices = getattr(action, "choices", None)
        if isinstance(choices, dict) and "ner" in choices:
            return choices["ner"].format_help()
    raise AssertionError("no ner command")


def test_n19_the_status_says_who_reads_english_text(fake_set, monkeypatch):
    st = service.default().status()["ner"]
    assert st["english_models"] == [] and st["english_text"] == "model_setting"
    fake_set([])
    monkeypatch.setattr(ne, "active_members", lambda: tuple(ne.MEMBERS))
    st = service.default().status()["ner"]
    assert st["english_models"] == [m.model_key for m in ne.MEMBERS] and st["english_text"] == "english_models"


# ---------------------------------------------------------------------------
# M08, M16, M17: the last check of the service on small-letter forms
# ---------------------------------------------------------------------------

@pytest.fixture
def svc_en(tmp_path, monkeypatch):
    monkeypatch.delenv("RAGBASE_SHIELD_MULTI_DOSSIER", raising=False)
    monkeypatch.delenv("RAGBASE_SHIELD_DOSSIER", raising=False)
    monkeypatch.delenv("RAGBASE_SHIELD_LANGUAGE", raising=False)
    monkeypatch.setenv("RAGBASE_SHIELD_LOCALE", "en")
    service.reset()

    def dossier(name: str, people=(), orgs=(), model_orgs=(), model_people=()) -> str:
        folder = tmp_path / name
        folder.mkdir()
        (folder / "note.txt").write_text("File note.\n", encoding="utf-8")
        code = service.add_dossier(folder)["code"]
        for p in people:
            service.register(code, "PERSON", p)
        for o in orgs:
            service.register(code, "ORG", o)
        d = service.default()._dossier(code)
        for kind, values in (("ORG", model_orgs), ("PERSON", model_people)):
            for v in values:  # a name that only a model read (source "ner"), as the masker stores it
                d.add(kind, v, service._safe_norm(kind, v), source="ner")
        return code

    yield dossier
    service.reset()


LEASE = ("We spoke to {} about the lease, and they agreed to the completion date and to the costs of the inquiry "
         "before the tribunal.")


def test_m08_owners_of_both_name_kinds_are_read():
    # the unit: a person that only a model read, and a client company of the same words that the user registered
    class _D:
        code = "DOSSIER_1"
        made = [0]

        def __init__(self, ents):
            self._ents = ents
            self.made[0] += 1
            self.revision = ("u", self.made[0])  # a new version of the dossier: the index is built again

        def all(self):
            return list(self._ents)

    class _E:
        def __init__(self, kind, value, source):
            self.kind, self.value, self.source = kind, value, source
            self.norm = service._safe_norm(kind, value)
            self.code = kind + value

    svc = service.default()
    hit = Span(0, 13, "PERSON", "harbour light", "dictionary")
    model_person = _E("PERSON", "Harbour Light", "ner")
    assert svc._model_only_hit(_D([model_person]), hit)
    assert not svc._model_only_hit(_D([model_person, _E("ORG", "Harbour Light Limited", "manual")]), hit)
    assert svc._model_only_hit(_D([model_person, _E("ORG", "Harbour Light Trust", "ner")]), hit)
    assert not svc._model_only_hit(_D([_E("ORG", "Harbour Light", "ner")]), hit)  # no owner of the hit's kind
    svc._indexes.pop("DOSSIER_1", None)


@pytest.mark.parametrize("own", [True, False])
def test_m08_a_client_company_of_another_kind_keeps_the_small_letter_form_replaced(svc_en, own):
    # in this dossier and in another one: a model read a person "Harbour Light"; the client is "Harbour Light Limited"
    other = svc_en("first", people=["Corwin Hadleigh"], orgs=["Harbour Light Limited"],
                   model_people=["Harbour Light"])
    mine = other if own else svc_en("second", people=["Ysolde Okonedo"])
    out = service.default().guard_output(LEASE.format("harbour light"), mine)
    assert "harbour light" not in out, out
    assert "the completion date" in out


@pytest.mark.parametrize("own", [True, False])
@pytest.mark.parametrize("value, form", [("Green-Wood", "green-wood"), ("Green Wood", "green-wood"),
                                         ("Baker's", "baker's"), ("Stonegate", "stonegate")])
def test_m08_hyphen_and_possessive_forms_of_a_client_name_are_replaced(svc_en, value, form, own):
    other = svc_en("first", people=["Corwin Hadleigh"], orgs=[value])
    mine = other if own else svc_en("second", people=["Ysolde Okonedo"])
    out = service.default().guard_output(LEASE.format(form), mine)
    assert form not in out, out


@pytest.mark.parametrize("own", [True, False])
@pytest.mark.parametrize("value, form", [("Green-Wood", "green-wood"), ("Baker's", "baker's")])
def test_m08_a_one_word_value_of_a_model_keeps_its_hyphen_and_possessive_forms_replaced(svc_en, value, form, own):
    # the strict rule of 0.4.5 for a whole one-word value: letters only, whoever read the value
    other = svc_en("first", people=["Corwin Hadleigh"], model_orgs=[value])
    mine = other if own else svc_en("second", people=["Ysolde Okonedo"])
    out = service.default().guard_output(LEASE.format(form), mine)
    assert form not in out, out


def test_m08_controls_ordinary_words_still_stay(svc_en):
    # 0.4.5 round 2 (B3): a one-word value that is an ordinary word, in small letters; round 3: a phrase of a model
    other = svc_en("first", people=["Corwin Hadleigh"], orgs=["Premium"],
                   model_orgs=["Human Rights Building", "Human-Rights Watch Panel"])
    mine = svc_en("second", people=["Ysolde Okonedo"], orgs=["Completion"])
    text = ("The premium was paid before the completion date, and the court found that respect for human rights "
            "and for human-rights law did not require a hearing before the tribunal.")
    svc = service.default()
    assert svc.guard_output(text, mine) == text
    assert svc.guard_output(text, other) == text


def test_m16_a_leading_article_is_accepted():
    assert cg.lower_common_phrase("a widowed mother's allowance")  # the example of the docstring
    assert cg.lower_common_phrase("the human rights")
    assert cg.lower_common_phrase("an annual allowance")
    # controls: an article alone, an article as the last word, a name word after the article
    assert not cg.lower_common_phrase("a") and not cg.lower_common_phrase("the")
    assert not cg.lower_common_phrase("human rights the")
    assert not cg.lower_common_phrase("the quarrington")
    assert not cg.lower_common_phrase("a quarrington allowance")
    assert not cg.lower_common_phrase("of human rights")  # a function word that is no article
    # empty hyphen parts are no ordinary words
    assert not cg.lower_common_phrase("--rights--") and not cg.lower_common_phrase("human rights-")
    # unchanged readings
    assert cg.lower_common_phrase("human-rights") and cg.lower_common_phrase("respect for human rights")
    assert not cg.lower_common_phrase("Human rights") and not cg.lower_common_phrase("")


def test_m16_a_model_phrase_with_a_leading_article_stays_in_english_prose(svc_en):
    other = svc_en("first", people=["Corwin Hadleigh"], model_orgs=["A Widowed Mother's Allowance"])
    mine = svc_en("second", people=["Ysolde Okonedo"])
    text = ("The applicant claimed a widowed mother's allowance and relied on respect for human rights before the "
            "tribunal, which heard the appeal and gave its decision on the completion of the inquiry.")
    svc = service.default()
    assert svc.guard_output(text, mine) == text
    assert svc.guard_output(text, other) == text


def test_m16_control_a_client_phrase_with_a_leading_article_is_still_replaced(svc_en):
    other = svc_en("first", people=["Corwin Hadleigh"], orgs=["The Harbour Light"])
    mine = svc_en("second", people=["Ysolde Okonedo"])
    out = service.default().guard_output(LEASE.format("the harbour light"), mine)
    assert "harbour light" not in out, out


def test_m17_the_entity_phrases_are_indexed_once(svc_en, monkeypatch):
    names = ["Human Rights Building", "Widowed Mother's Allowance", "Harbour Light", "Annual Review Panel"]
    mine = svc_en("mine", people=["Ysolde Okonedo"], model_orgs=names, orgs=["Firth Mercantile Limited"])
    svc = service.default()
    d = svc._dossier(mine)

    def plain(sp) -> bool:  # the scan of 8be913f, with the owners of both name kinds (M08)
        toks = tuple(normalize.phrase_tokens(sp.value))
        n, owners = len(toks), 0
        for e in d.all():
            if e.kind not in ("PERSON", "ORG"):
                continue
            et = tuple(normalize.phrase_tokens(e.value))
            if any(et[i:i + n] == toks for i in range(len(et) - n + 1)):
                if e.source != "ner":
                    return False
                owners += e.kind == sp.kind
        return owners > 0

    hits = [Span(0, len(v), k, v, "dictionary") for k in ("ORG", "PERSON")
            for v in ("human rights", "rights", "harbour light", "widowed mother's allowance", "firth", "mercantile",
                      "firth mercantile", "annual review panel", "review", "okonedo", "light harbour", "tregwynt")]
    want = [plain(h) for h in hits]
    assert any(want) and not all(want)
    assert [svc._model_only_hit(d, h) for h in hits] == want
    count = [0]
    real = normalize.phrase_tokens

    def counted(*a, **k):
        count[0] += 1
        return real(*a, **k)

    monkeypatch.setattr(normalize, "phrase_tokens", counted)
    assert [svc._model_only_hit(d, h) for h in hits] == want
    assert count[0] == len(hits)  # the words of the hit only: no entity is split again
    assert svc._name_phrases(d) is svc._name_phrases(d)
    # a change of the dossier builds the index again
    service.register(mine, "ORG", "Human Rights Chambers")
    assert not svc._model_only_hit(d, hits[0])


# ---------------------------------------------------------------------------
# P07, M11: mixed French and English texts give the bytes of 0.4.4 when the engine reads them as French
# ---------------------------------------------------------------------------

# P07-TEXTS-BEGIN
P07_TEXTS = {
    "fr_mail_en_greeting": (
        "Hi Maëlys,\n\nJe vous confirme la réception du dossier de Mme Clotilde Berrivan. Le premium sera versé "
        "jeudi, avant l'audience du tribunal de commerce de Nantes.\n\nBien cordialement,\nOdilon Kervella"),
    "fr_mail_en_signoff": (
        "Bonjour Maître,\n\nNous avons bien reçu les conclusions adverses dans l'affaire Berrivan. Pouvez-vous nous "
        "rappeler avant vendredi ?\n\nBest regards,\nOdilon Kervella\nSenior Associate"),
    "fr_judgment_en_quote": (
        "Attendu que la société Firth Mercantile Limited soutient que la clause stipule : « The Supplier shall pay "
        "the premium on Thursday and shall respect human rights at all times » ; que la cour d'appel de Rennes a "
        "retenu que cette clause liait M. Odilon Kervella, gérant de la société ;"),
    "fr_mail_en_signature_block": (
        "Chère Madame Berrivan,\n\nVeuillez trouver ci-joint le projet de protocole. Merci de nous le retourner "
        "signé avant le 12 mars.\n\nOdilon Kervella\nPartner | Dispute Resolution\nKervella & Treloar LLP\n"
        "12 Example Road, Osterby\nT: +44 20 7946 0999 | odilon.kervella@kervella-treloar.example"),
    "fr_short_5_words": "Merci, vu avec Clotilde Berrivan.",
    "fr_short_8_words": "Ok pour jeudi, je préviens Odilon Kervella demain.",
    "fr_short_en_words": "Le meeting avec Treloar est reporté à Thursday, ok ?",
    "fr_short_12_words": "Peux-tu envoyer le draft du contrat premium à Maëlys Le Goffic avant midi ?",
    "fr_short_20_words": (
        "Rappel : la réunion avec la société Firth Mercantile et Mme Berrivan aura lieu jeudi à 10 h au cabinet, "
        "merci de confirmer."),
    "fr_note_en_terms": (
        "Note au dossier : le client veut un closing avant fin mars. Le Share Purchase Agreement signé par Clotilde "
        "Berrivan prévoit un earn-out, et le base salary du dirigeant reste dû par Firth Mercantile."),
    "en_text_fr_names": (
        "Dear Sir,\n\nWe act for Madame Clotilde Berrivan of 14 rue des Lilas, 44000 Nantes. Our client met "
        "Mr Odilon Kervella in Rennes on Thursday and paid the premium to Firth Mercantile Limited.\n\n"
        "Yours faithfully,\nMaëlys Le Goffic"),
    "en_mail_fr_signoff": (
        "Hello Odilon,\n\nThanks for the draft. The base salary and the premium are fine for us, and Treloar agreed "
        "to the completion date.\n\nBien à vous,\nClotilde Berrivan"),
}
# P07-TEXTS-END

P07_OTHER_PEOPLE = ("Orsolwen Treloar",)
P07_OTHER_ORGS = ("Firth Mercantile Limited", "Premium", "Human Rights Building")
P07_OWN_PEOPLE = ("Clotilde Berrivan",)


def p07_outputs(folder, text: str) -> dict:
    """What Shield gives for one text with the default settings (French labels, language "auto"): the masked text
    of ``mask_text`` in a dossier, the last check alone on the raw text, and the masker's own output without a
    dossier. Another dossier of the same home holds a person, a client company and two values of ordinary English
    words. Runs unchanged on 0.4.4 (the stored outputs below were made so)."""
    service.reset()
    try:
        codes = []
        for name, people, orgs in (("autre", P07_OTHER_PEOPLE, P07_OTHER_ORGS), ("mien", P07_OWN_PEOPLE, ())):
            sub = folder / name
            sub.mkdir(parents=True)
            (sub / "note.txt").write_text("Note.\n", encoding="utf-8")
            code = service.add_dossier(sub)["code"]
            for p in people:
                service.register(code, "PERSON", p)
            for o in orgs:
                service.register(code, "ORG", o)
            codes.append(code)
        mine = codes[1]
        guard = service.default().guard_output(text, mine)
        masked = service.mask_text(text, mine)["masked"]
        bare = Masker(MemoryStore()).mask(text)
        return {"mask": masked, "guard": guard, "bare": bare.text, "language": bare.language}
    finally:
        service.reset()


# P07-BASE-BEGIN
P07_BASE: dict = {'en_mail_fr_signoff': {'bare': 'Hello Odilon,\n'
                                '\n'
                                'Thanks for the draft. The base salary and the premium are fine for us, and '
                                'Treloar agreed to the completion date.\n'
                                '\n'
                                'Bien à vous,\n'
                                'PERSONNE_A',
                        'guard': 'Hello Odilon,\n'
                                 '\n'
                                 'Thanks for the draft. The base salary and the SOCIETE_A are fine for us, and '
                                 'PERSONNE_B agreed to the completion date.\n'
                                 '\n'
                                 'Bien à vous,\n'
                                 'PERSONNE_A',
                        'language': 'en',
                        'mask': 'Hello Odilon,\n'
                                '\n'
                                'Thanks for the draft. The base salary and the SOCIETE_A are fine for us, and '
                                'PERSONNE_B agreed to the completion date.\n'
                                '\n'
                                'Bien à vous,\n'
                                'PERSONNE_A'},
 'en_text_fr_names': {'bare': 'Dear Sir,\n'
                              '\n'
                              'We act for Madame PERSONNE_A of ADRESSE_1. Our client met Mr PERSONNE_B in Rennes '
                              'on Thursday and paid the premium to SOCIETE_A Limited.\n'
                              '\n'
                              'Yours faithfully,\n'
                              'PERSONNE_C',
                      'guard': 'Dear Sir,\n'
                               '\n'
                               'We act for Madame PERSONNE_A of 14 rue des Lilas, 44000 Nantes. Our client met Mr '
                               'Odilon Kervella in Rennes on Thursday and paid the SOCIETE_B to SOCIETE_A.\n'
                               '\n'
                               'Yours faithfully,\n'
                               'Maëlys Le Goffic',
                      'language': 'en',
                      'mask': 'Dear Sir,\n'
                              '\n'
                              'We act for Madame PERSONNE_A of ADRESSE_1. Our client met Mr PERSONNE_B in Rennes '
                              'on Thursday and paid the SOCIETE_B to SOCIETE_A.\n'
                              '\n'
                              'Yours faithfully,\n'
                              'PERSONNE_C'},
 'fr_judgment_en_quote': {'bare': 'Attendu que la société SOCIETE_A Limited soutient que la clause stipule : « The '
                                  'Supplier shall pay the premium on Thursday and shall respect human rights at '
                                  "all times » ; que la cour d'appel de Rennes a retenu que cette clause liait M. "
                                  'PERSONNE_A, gérant de la société ;',
                          'guard': 'Attendu que la société SOCIETE_C soutient que la clause stipule : « The '
                                   'Supplier shall pay the SOCIETE_B on Thursday and shall respect SOCIETE_A at '
                                   "all times » ; que la cour d'appel de Rennes a retenu que cette clause liait M. "
                                   'Odilon Kervella, gérant de la société ;',
                          'language': 'fr',
                          'mask': 'Attendu que la société SOCIETE_C soutient que la clause stipule : « The '
                                  'Supplier shall pay the SOCIETE_B on Thursday and shall respect SOCIETE_A at all '
                                  "times » ; que la cour d'appel de Rennes a retenu que cette clause liait M. "
                                  'PERSONNE_B, gérant de la société ;'},
 'fr_mail_en_greeting': {'bare': 'Hi Maëlys,\n'
                                 '\n'
                                 'Je vous confirme la réception du dossier de Mme PERSONNE_A. Le premium sera '
                                 "versé jeudi, avant l'audience du tribunal de commerce de Nantes.\n"
                                 '\n'
                                 'Bien cordialement,\n'
                                 'PERSONNE_B',
                         'guard': 'Hi Maëlys,\n'
                                  '\n'
                                  'Je vous confirme la réception du dossier de Mme PERSONNE_A. Le SOCIETE_A sera '
                                  "versé jeudi, avant l'audience du tribunal de commerce de Nantes.\n"
                                  '\n'
                                  'Bien cordialement,\n'
                                  'Odilon Kervella',
                         'language': 'fr',
                         'mask': 'Hi Maëlys,\n'
                                 '\n'
                                 'Je vous confirme la réception du dossier de Mme PERSONNE_A. Le SOCIETE_A sera '
                                 "versé jeudi, avant l'audience du tribunal de commerce de Nantes.\n"
                                 '\n'
                                 'Bien cordialement,\n'
                                 'PERSONNE_B'},
 'fr_mail_en_signature_block': {'bare': 'Chère Madame PERSONNE_B,\n'
                                        '\n'
                                        'Veuillez trouver ci-joint le projet de protocole. Merci de nous le '
                                        'retourner signé avant le 12 mars.\n'
                                        '\n'
                                        'PERSONNE_A\n'
                                        'Partner | Dispute Resolution\n'
                                        'SOCIETE_A LLP\n'
                                        'ADRESSE_1, Osterby\n'
                                        'T: TEL_1 | EMAIL_1',
                                'guard': 'Chère Madame PERSONNE_A,\n'
                                         '\n'
                                         'Veuillez trouver ci-joint le projet de protocole. Merci de nous le '
                                         'retourner signé avant le 12 mars.\n'
                                         '\n'
                                         'Odilon Kervella\n'
                                         'Partner | Dispute Resolution\n'
                                         'Kervella & PERSONNE_B LLP\n'
                                         '12 Example Road, Osterby\n'
                                         'T: +44 20 7946 0999 | odilon.kervella@kervella-treloar.example',
                                'language': 'fr',
                                'mask': 'Chère Madame PERSONNE_A,\n'
                                        '\n'
                                        'Veuillez trouver ci-joint le projet de protocole. Merci de nous le '
                                        'retourner signé avant le 12 mars.\n'
                                        '\n'
                                        'PERSONNE_C\n'
                                        'Partner | Dispute Resolution\n'
                                        'SOCIETE_A LLP\n'
                                        'ADRESSE_1, Osterby\n'
                                        'T: TEL_1 | EMAIL_1'},
 'fr_mail_en_signoff': {'bare': 'Bonjour Maître,\n'
                                '\n'
                                "Nous avons bien reçu les conclusions adverses dans l'affaire Berrivan. "
                                'Pouvez-vous nous rappeler avant vendredi ?\n'
                                '\n'
                                'Best regards,\n'
                                'PERSONNE_A\n'
                                'Senior Associate',
                        'guard': 'Bonjour Maître,\n'
                                 '\n'
                                 "Nous avons bien reçu les conclusions adverses dans l'affaire PERSONNE_A. "
                                 'Pouvez-vous nous rappeler avant vendredi ?\n'
                                 '\n'
                                 'Best regards,\n'
                                 'Odilon Kervella\n'
                                 'Senior Associate',
                        'language': 'fr',
                        'mask': 'Bonjour Maître,\n'
                                '\n'
                                "Nous avons bien reçu les conclusions adverses dans l'affaire PERSONNE_A. "
                                'Pouvez-vous nous rappeler avant vendredi ?\n'
                                '\n'
                                'Best regards,\n'
                                'PERSONNE_B\n'
                                'Senior Associate'},
 'fr_note_en_terms': {'bare': 'Note au dossier : le client veut un closing avant fin mars. Le Share Purchase '
                              'Agreement signé par PERSONNE_A prévoit un earn-out, et le base salary du dirigeant '
                              'reste dû par Firth Mercantile.',
                      'guard': 'Note au dossier : le client veut un closing avant fin mars. Le Share Purchase '
                               'Agreement signé par PERSONNE_A prévoit un earn-out, et le base salary du dirigeant '
                               'reste dû par SOCIETE_A.',
                      'language': 'fr',
                      'mask': 'Note au dossier : le client veut un closing avant fin mars. Le Share Purchase '
                              'Agreement signé par PERSONNE_A prévoit un earn-out, et le base salary du dirigeant '
                              'reste dû par SOCIETE_A.'},
 'fr_short_12_words': {'bare': 'Peux-tu envoyer le draft du contrat premium à PERSONNE_A avant midi ?',
                       'guard': 'Peux-tu envoyer le draft du contrat SOCIETE_A à Maëlys Le Goffic avant midi ?',
                       'language': 'fr',
                       'mask': 'Peux-tu envoyer le draft du contrat SOCIETE_A à PERSONNE_B avant midi ?'},
 'fr_short_20_words': {'bare': 'Rappel : la réunion avec la société SOCIETE_A et Mme PERSONNE_A aura lieu jeudi à '
                               '10 h au cabinet, merci de confirmer.',
                       'guard': 'Rappel : la réunion avec la société SOCIETE_A et Mme PERSONNE_A aura lieu jeudi à '
                                '10 h au cabinet, merci de confirmer.',
                       'language': 'fr',
                       'mask': 'Rappel : la réunion avec la société SOCIETE_A et Mme PERSONNE_A aura lieu jeudi à '
                               '10 h au cabinet, merci de confirmer.'},
 'fr_short_5_words': {'bare': 'Merci, vu avec PERSONNE_A.',
                      'guard': 'Merci, vu avec PERSONNE_A.',
                      'language': 'fr',
                      'mask': 'Merci, vu avec PERSONNE_A.'},
 'fr_short_8_words': {'bare': 'Ok pour jeudi, je préviens PERSONNE_A demain.',
                      'guard': 'Ok pour jeudi, je préviens Odilon Kervella demain.',
                      'language': 'fr',
                      'mask': 'Ok pour jeudi, je préviens PERSONNE_B demain.'},
 'fr_short_en_words': {'bare': 'Le meeting avec Treloar est reporté à Thursday, ok ?',
                       'guard': 'Le meeting avec PERSONNE_B est reporté à Thursday, ok ?',
                       'language': 'fr',
                       'mask': 'Le meeting avec PERSONNE_B est reporté à Thursday, ok ?'}}
# P07-BASE-END


@pytest.fixture
def default_settings(monkeypatch):
    for name in ("RAGBASE_SHIELD_MULTI_DOSSIER", "RAGBASE_SHIELD_DOSSIER", "RAGBASE_SHIELD_LANGUAGE",
                 "RAGBASE_SHIELD_LOCALE", "RAGBASE_SHIELD_NER", "RAGBASE_SHIELD_REPLACEMENT"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("RAGBASE_SHIELD_NER", "off")  # the stored outputs are Rapide
    yield


def test_p07_the_stored_outputs_cover_every_text():
    assert sorted(P07_BASE) == sorted(P07_TEXTS) and len(P07_TEXTS) == 12


@pytest.mark.parametrize("key", sorted(P07_TEXTS))
def test_p07_m11_a_text_read_as_french_gives_the_bytes_of_044(key, tmp_path, default_settings):
    text = P07_TEXTS[key]
    got = p07_outputs(tmp_path / "p07", text)
    base = P07_BASE[key]
    judge = cg.ProseJudge(text, None, False)
    if got["language"] == "fr":
        # the masker reads the text as French: the masker output and the whole service path are those of 0.4.4
        assert base["language"] == "fr"
        assert got["bare"] == base["bare"]
        assert got["mask"] == base["mask"]
    if not judge.english():
        # the last check reads the text as not English: the 0.4.4 rule, byte for byte
        assert got["guard"] == base["guard"]
    if key.startswith("fr_"):
        assert got["language"] == "fr" and not judge.english(), "a French text must be read as French"


def test_p07_the_language_test_reads_the_french_texts_as_french():
    for key, text in P07_TEXTS.items():
        if key.startswith("fr_"):
            assert lc.detect_language(text, default="fr") == "fr", key
            assert not cg.english_text(text, None, False), key


def test_n19_the_ner_status_lines_say_who_reads_english_text(tmp_path, monkeypatch):
    """Review N19, status lines of ``ner status`` and ``doctor`` (engine/ner_en.py): the same sentence as the help."""
    monkeypatch.setenv("RAGBASE_SHIELD_MODELS_DIR", str(tmp_path / "empty"))
    monkeypatch.delenv("RAGBASE_SHIELD_NER_EN", raising=False)
    for lang, words in (("en", "until then the chosen model reads English text"),
                        ("fr", "le modèle choisi lit le texte anglais")):
        lines = ne.status_lines(lang)
        assert len(lines) == 1 and "ner download" in lines[0][2] and words in lines[0][2], lines
    monkeypatch.setattr(ne, "_snapshot", lambda key: tmp_path)
    monkeypatch.setattr(ne.nr, "_importable", lambda name: True)
    for lang, words in (("en", ": read English text, whatever model is chosen"),
                        ("fr", " : lisent le texte anglais, quel que soit le modèle choisi")):
        (level, _label, value), = ne.status_lines(lang)
        assert level == "OK" and value == "+".join(m.key for m in ne.active_members()) + words

