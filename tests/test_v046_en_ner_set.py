"""0.4.6 (round 3, lane "ner"): the English model set of Précis (engine/ner_en.py), its windows, its ensemble rule,
the "vote" signal of the merge, the masker path for English text and the download of the pinned models.

No model is loaded: fake members stand in for GLiNER. French text never reaches the English set. Invented data only
(invented people, firms, streets; .test domains; Ofcom drama phone ranges).
"""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from ragbase_shield.engine import Masker, MemoryStore
from ragbase_shield.engine import merge as mg
from ragbase_shield.engine import ner as nr
from ragbase_shield.engine import ner_en as ne


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

K = ne.MEMBERS[0]
U = ne.MEMBERS[1]


def _find(text: str, needle: str, nth: int = 0) -> tuple[int, int]:
    i = -1
    for _ in range(nth + 1):
        i = text.index(needle, i + 1)
    return i, i + len(needle)


def _ms(text, needle, label, score, nth=0):
    s, e = _find(text, needle, nth)
    return ne.MemberSpan(s, e, label, score)


class _FakeEnsemble:
    """Stands in for the loaded English set: fixed finds per text, and a record of the texts it read."""

    name = "en:fake"

    def __init__(self, finds):
        self.finds = finds  # [(surface, kind, label, score, votes)]
        self.calls: list[str] = []

    def run(self, text):
        self.calls.append(text)
        out = []
        for surface, kind, label, score, votes in self.finds:
            i = text.find(surface)
            while i >= 0:
                out.append(ne.EnSpan(i, i + len(surface), kind, label, score, frozenset(votes)))
                i = text.find(surface, i + 1)
        out.sort(key=lambda f: (f.start, f.end))
        return out


@pytest.fixture
def fake_set(monkeypatch):
    def install(finds):
        ens = _FakeEnsemble(finds)
        monkeypatch.setattr(ne, "installed", lambda: True)
        monkeypatch.setattr(ne, "load_ensemble", lambda: ens)
        return ens

    return install


# ---------------------------------------------------------------------------
# Word windows
# ---------------------------------------------------------------------------


def _offsets(n):
    return [(i * 6, i * 6 + 5) for i in range(n)]


def test_windows_cover_every_word_and_cores_split_them_without_gap():
    n = 1000
    wins = ne.word_windows(_offsets(n), [1] * n, words=256, overlap=48, budget=400)
    assert wins[0][0] == 0 and wins[-1][1] == n
    assert all(b - a <= 256 for a, b, _ca, _cb in wins)
    cores = [(ca, cb) for _a, _b, ca, cb in wins]
    assert cores[0][0] == 0 and cores[-1][1] == n
    assert all(cores[i][1] == cores[i + 1][0] for i in range(len(cores) - 1))
    # a window overlaps the next one by the overlap (at most half the window), and its core is inside it
    for (a, b, ca, cb), nxt in zip(wins, wins[1:]):
        assert b - nxt[0] == 48 and a <= ca <= cb <= b


def test_windows_respect_the_token_budget_and_one_long_word_is_a_window():
    costs = [3] * 50 + [500] + [3] * 50
    wins = ne.word_windows(_offsets(101), costs, words=256, overlap=10, budget=60)
    assert any(a == 50 and b == 51 for a, b, _ca, _cb in wins)  # the long word alone
    for a, b, _ca, _cb in wins:
        if b - a > 1:
            assert sum(costs[a:b]) <= 60
    covered = set()
    for a, b, ca, cb in wins:
        covered.update(range(ca, cb))
    assert covered == set(range(101))


def test_windows_of_a_short_text_and_of_no_text():
    assert ne.word_windows(_offsets(5), [1] * 5, words=256, overlap=48, budget=400) == [(0, 5, 0, 5)]
    assert ne.word_windows([], [], words=256, overlap=48, budget=400) == []


class _FakeModel:
    """A fake GLiNER: every window, the finds of fixed surfaces, with the window offsets."""

    def __init__(self, finds):
        self.finds = finds
        self.windows: list[str] = []

    def inference(self, texts, labels, threshold=0.5, flat_ner=True, batch_size=8):
        self.windows.extend(texts)
        out = []
        for t in texts:
            ents = []
            for surface, label, score in self.finds:
                i = t.find(surface)
                while i >= 0:
                    ents.append({"start": i, "end": i + len(surface), "text": surface, "label": label,
                                 "score": score})
                    i = t.find(surface, i + 1)
            out.append(ents)
        return out


def _member_with(model, member, words=8, overlap=4):
    gm = ne.GlinerMember.__new__(ne.GlinerMember)
    gm.member = ne.Member(**{**member.__dict__, "words": words, "overlap": overlap})
    gm.key = member.key
    gm.name = "gliner:" + member.key
    gm.labels = [label for label, _k in member.labels]
    gm.kinds = member.label_kinds()
    gm._model = model
    gm._limit = 512
    gm._prompt_tokens = 10
    gm.word_offsets = lambda text: [(m.start(), m.end()) for m in __import__("re").finditer(r"\S+", text)]
    gm.word_costs = lambda text, offs: [1] * len(offs)
    return gm


def test_member_reads_each_find_once_from_the_window_that_holds_its_start():
    text = "one two three four Velloway Quist five six seven eight nine ten eleven Velloway Quist twelve"
    model = _FakeModel([("Velloway Quist", "name", 0.9)])
    gm = _member_with(model, K, words=8, overlap=4)
    spans = gm.spans(text)
    starts = [text[s.start:s.end] for s in spans]
    assert starts == ["Velloway Quist", "Velloway Quist"]  # two mentions, each read once (windows overlap)
    assert len(model.windows) > 2
    assert all(text[s.start:s.end] == "Velloway Quist" for s in spans)


def test_member_drops_a_find_whose_text_is_not_at_its_offsets():
    class Liar(_FakeModel):
        def inference(self, texts, labels, **kw):
            return [[{"start": 0, "end": 4, "text": "nope", "label": "name", "score": 0.9}] for _t in texts]

    gm = _member_with(Liar([]), K)
    assert gm.spans("Halbrook wrote today.") == []


# ---------------------------------------------------------------------------
# The ensemble rule
# ---------------------------------------------------------------------------


def test_one_sure_member_keeps_a_find_alone():
    text = "Mr Oswin Threlkeld signed."
    found = {K.key: [_ms(text, "Oswin Threlkeld", "name", 0.9)], U.key: []}
    out = ne.combine(text, found, ne.MEMBERS)
    assert [(text[o.start:o.end], o.kind, sorted(o.votes)) for o in out] == [("Oswin Threlkeld", "PERSON", [K.key])]


def test_two_unsure_members_keep_a_find_together_and_one_does_not():
    text = "Report by Tamsin Okonkwo-Frey."
    weak_k = _ms(text, "Tamsin Okonkwo-Frey", "name", 0.35)
    weak_u = _ms(text, "Tamsin Okonkwo-Frey", "person", 0.35)
    assert ne.combine(text, {K.key: [weak_k], U.key: []}, ne.MEMBERS) == []
    out = ne.combine(text, {K.key: [weak_k], U.key: [weak_u]}, ne.MEMBERS)
    assert len(out) == 1 and out[0].votes == frozenset({K.key, U.key})


def test_a_find_under_the_vote_score_is_no_vote():
    text = "Report by Tamsin Okonkwo-Frey."
    found = {K.key: [_ms(text, "Tamsin Okonkwo-Frey", "name", 0.1)],
             U.key: [_ms(text, "Tamsin Okonkwo-Frey", "person", 0.35)]}
    assert ne.combine(text, found, ne.MEMBERS) == []


def test_a_person_read_as_a_company_by_the_other_member_is_still_a_vote():
    text = "Letter from Quenby Halloran today."
    found = {K.key: [_ms(text, "Quenby Halloran", "name", 0.35)],
             U.key: [_ms(text, "Quenby Halloran", "company", 0.45)]}
    out = ne.combine(text, found, ne.MEMBERS)
    assert len(out) == 1 and len(out[0].votes) == 2


def test_overlapping_finds_of_one_kind_are_one_mention():
    text = "Witness: Mr Oswin Threlkeld of Dunbrook."
    found = {K.key: [_ms(text, "Oswin", "first name", 0.9), _ms(text, "Threlkeld", "last name", 0.9)],
             U.key: [_ms(text, "Mr Oswin Threlkeld", "person", 0.95)]}
    out = ne.combine(text, found, ne.MEMBERS)
    assert [text[o.start:o.end] for o in out] == ["Mr Oswin Threlkeld"]


def test_a_town_alone_is_never_kept_and_joins_an_address_it_touches():
    text = "Send it to 12 Quarry Wynd, Dunbrook today. Dunbrook is quiet."
    found = {K.key: [_ms(text, "12 Quarry Wynd", "location street", 0.8),
                              _ms(text, "Dunbrook", "location city", 0.9, nth=0),
                              _ms(text, "Dunbrook", "location city", 0.9, nth=1)],
             U.key: []}
    out = ne.combine(text, found, ne.MEMBERS)
    assert [(text[o.start:o.end], o.kind) for o in out] == [("12 Quarry Wynd, Dunbrook", "ADDRESS")]


def test_a_dropped_label_is_never_a_candidate():
    text = "He paid 1,250 pounds for the drug."
    found = {K.key: [_ms(text, "1,250 pounds", "money", 0.99), _ms(text, "drug", "drug", 0.99)],
             U.key: []}
    assert ne.combine(text, found, ne.MEMBERS) == []


def test_combined_candidates_never_overlap():
    text = "Brackwater Thorne Analytics LLP of Kettlewick Lane"
    found = {K.key: [_ms(text, "Brackwater Thorne Analytics LLP", "organization", 0.9),
                              _ms(text, "Brackwater Thorne", "name", 0.9)],
             U.key: [_ms(text, "Kettlewick Lane", "full address", 0.9)]}
    out = ne.combine(text, found, ne.MEMBERS)
    for a, b in zip(out, out[1:]):
        assert a.end <= b.start


# ---------------------------------------------------------------------------
# The merge: the "vote" signal
# ---------------------------------------------------------------------------


def test_two_votes_give_the_vote_signal_and_one_does_not():
    text = "Minutes signed by Quenby Halloran."
    s, e = _find(text, "Quenby Halloran")
    spans = [(s, e, "PERSON", "knowledgator:name", 0.9)]
    two = mg.merge_ner(text, spans, lang="en", votes={(s, e): frozenset({"knowledgator", "urchade"})})
    one = mg.merge_ner(text, spans, lang="en", votes={(s, e): frozenset({"knowledgator"})})
    none = mg.merge_ner(text, spans, lang="en")
    assert mg.SIGNAL_VOTE in two[0].signals
    assert mg.SIGNAL_VOTE not in one[0].signals and mg.SIGNAL_VOTE not in none[0].signals


def test_a_company_of_ordinary_words_passes_with_two_votes():
    text = "The contract with Bright Path Foods was renewed."
    s, e = _find(text, "Bright Path Foods")
    spans = [(s, e, "ORG", "urchade:company", 0.7)]
    assert mg.merge_ner(text, spans, lang="en") == []
    kept = mg.merge_ner(text, spans, lang="en", votes={(s, e): frozenset({"knowledgator", "urchade"})})
    assert [text[m.start:m.end] for m in kept] == ["Bright Path Foods"]


def test_identity_numbers_of_the_english_set_are_candidates_with_their_shape():
    text = "Passport number 999000123 and tax number QX41-7720-55."
    a = _find(text, "999000123")
    b = _find(text, "QX41-7720-55")
    spans = [(a[0], a[1], "ID_CODE", "knowledgator:passport number", 0.9),
             (b[0], b[1], "ID_CODE", "urchade:tax number", 0.9)]
    assert mg.merge_ner(text, spans, lang="en") == []  # the default policy: the review list only
    kept = mg.merge_ner(text, spans, lang="en", model_kinds=mg.EN_SET_KINDS)
    assert {text[m.start:m.end] for m in kept} == {"999000123", "QX41-7720-55"}
    assert mg.merge_ner("In 2026 it ended.", [(3, 7, "ID_CODE", "x", 0.9)], lang="en",
                        model_kinds=mg.EN_SET_KINDS) == []  # a year is no identity number


# ---------------------------------------------------------------------------
# The masker: English text gets the set, French text never does
# ---------------------------------------------------------------------------


def test_english_text_is_masked_with_the_set_and_a_voted_name_at_every_mention(fake_set):
    ens = fake_set([("Oswin Threlkeld", "PERSON", "knowledgator:name", 0.95, ("knowledgator", "urchade"))])
    m = Masker(MemoryStore(locale="en"), locale="en", language="en")
    r = m.mask("The claimant Oswin Threlkeld wrote to the court. Later, Threlkeld asked for costs.")
    assert "Oswin" not in r.text and "Threlkeld" not in r.text, r.text
    assert ens.calls and r.ner == "en:fake"


def test_french_text_never_reaches_the_english_set(fake_set, monkeypatch):
    ens = fake_set([("Clotilde Berrivan", "PERSON", "knowledgator:name", 0.95, ("knowledgator", "urchade"))])
    m = Masker(MemoryStore(locale="fr"), locale="fr", language="fr", use_ner=False)
    m.use_ner = True
    m._backend = None
    m._backend_tried = True
    r = m.mask("Le dossier de Mme Clotilde Berrivan est prêt pour l'audience.")
    assert ens.calls == []
    assert r.ner == ""


def test_court_names_and_rule_citations_stay_readable_with_the_set(fake_set):
    fake_set([("High Court", "ORG", "urchade:organization", 0.9, ("urchade",)),
              ("Civil Procedure Rules", "ORG", "urchade:organization", 0.9, ("knowledgator", "urchade")),
              ("Briony Pemberly", "PERSON", "knowledgator:name", 0.95, ("knowledgator", "urchade"))])
    m = Masker(MemoryStore(locale="en"), locale="en", language="en")
    r = m.mask("Briony Pemberly applied to the High Court under rule 3.4 of the Civil Procedure Rules.")
    assert "High Court" in r.text and "Civil Procedure Rules" in r.text, r.text
    assert "Briony" not in r.text, r.text


def test_the_set_failing_never_breaks_the_masking(fake_set):
    ens = fake_set([])

    def boom(text):
        raise RuntimeError("model crashed")

    ens.run = boom
    m = Masker(MemoryStore(locale="en"), locale="en", language="en")
    r = m.mask("Mr Oswin Threlkeld wrote on 3 June.")
    assert "Threlkeld" not in r.text  # the rules still work


# ---------------------------------------------------------------------------
# Settings, installed check, download
# ---------------------------------------------------------------------------


def _fake_snapshot(root: Path, spec: nr.ModelSpec, rev: str | None = None) -> Path:
    snap = root / ("models--" + spec.repo.replace("/", "--")) / "snapshots" / (rev or spec.revision or "abc")
    snap.mkdir(parents=True)
    (snap / spec.config[0]).write_text("{}", encoding="utf-8")
    (snap / spec.weights[0]).write_bytes(b"\0")
    return snap


def test_the_english_set_is_off_without_its_pinned_snapshots(tmp_path, monkeypatch):
    monkeypatch.setenv("RAGBASE_SHIELD_MODELS_DIR", str(tmp_path))
    monkeypatch.setattr(nr, "_importable", lambda name: True)
    assert not ne.installed()
    _fake_snapshot(tmp_path, nr.MODELS["knowledgator_base"])
    _fake_snapshot(tmp_path, nr.MODELS["urchade"], rev="0000other")  # another revision is not used
    assert not ne.installed()
    _fake_snapshot(tmp_path, nr.MODELS["urchade"])
    assert ne.installed()
    monkeypatch.setenv("RAGBASE_SHIELD_NER_EN", "off")
    assert not ne.installed()
    monkeypatch.setenv("RAGBASE_SHIELD_NER_EN", "auto")
    monkeypatch.setenv("RAGBASE_SHIELD_NER", "off")
    assert not ne.installed()


def test_pinned_snapshot_is_preferred_and_pinned_only_refuses_others(tmp_path):
    spec = nr.MODELS["urchade"]
    other = _fake_snapshot(tmp_path, spec, rev="0000other")
    assert nr.snapshot_dir(spec, roots=[tmp_path]) == other
    assert nr.snapshot_dir(spec, roots=[tmp_path], pinned_only=True) is None
    pinned = _fake_snapshot(tmp_path, spec)
    assert nr.snapshot_dir(spec, roots=[tmp_path]) == pinned
    assert nr.snapshot_dir(spec, roots=[tmp_path], pinned_only=True) == pinned


def test_download_plan_of_precis_names_every_model_and_its_revision(tmp_path, capsys):
    assert nr.download_model(models_dir_path=tmp_path / "dl", dry_run=True) == []
    text = capsys.readouterr().out
    for key in nr.PRECIS_KEYS:
        assert nr.MODELS[key].repo in text
    assert "revision 2c451d6e" in text and "revision 1fcf13e8" in text
    assert nr._download_keys("english") == ("knowledgator_base_ft2", "urchade")
    assert nr._download_keys("all") == nr.PRECIS_KEYS
    with pytest.raises(ValueError):
        nr._download_keys("nope")


def test_main_ref_names_the_pinned_commit_once(tmp_path):
    nr._write_main_ref(tmp_path, "microsoft/mdeberta-v3-base", "a0484667")
    ref = tmp_path / "models--microsoft--mdeberta-v3-base" / "refs" / "main"
    assert ref.read_text(encoding="utf-8") == "a0484667"
    nr._write_main_ref(tmp_path, "microsoft/mdeberta-v3-base", "ffffffff")
    assert ref.read_text(encoding="utf-8") == "a0484667"


def test_status_lines_show_the_english_set(tmp_path, monkeypatch):
    monkeypatch.setenv("RAGBASE_SHIELD_MODELS_DIR", str(tmp_path / "empty"))
    lines = nr.status_lines("en")
    assert any(label.startswith("English models") and "ner download" in value for _l, label, value in lines)


def test_member_thresholds_are_at_least_the_floor():
    for m in ne.MEMBERS:
        for _kind, v in m.vote:
            assert v >= m.floor
        for kind, v in m.solo:
            assert v >= m.vote_min(kind)
        assert {k for _l, k in m.labels} <= set(ne.EN_KINDS) | {""}


def test_a_postcode_alone_of_the_english_set_needs_a_postcode_shape():
    text = "Post it to ZZ9 9ZZ or to 99999-0001; the fee was 2026 in total, and 12 more."
    spans = [(*_find(text, "ZZ9 9ZZ"), "ADDRESS", "knowledgator:location zip", 0.8),
             (*_find(text, "99999-0001"), "ADDRESS", "urchade:postal code", 0.8),
             (*_find(text, "2026"), "ADDRESS", "knowledgator:location zip", 0.8),
             (*_find(text, "12"), "ADDRESS", "knowledgator:location zip", 0.8)]
    kept = mg.merge_ner(text, spans, lang="en", model_kinds=mg.EN_SET_KINDS)
    assert {text[m.start:m.end] for m in kept} == {"ZZ9 9ZZ", "99999-0001"}
    # an address find that is not a postcode keeps the street check ("Dunbrook" alone is no address)
    town = "It is near Dunbrook."
    assert mg.merge_ner(town, [(*_find(town, "Dunbrook"), "ADDRESS", "urchade:full address", 0.9)], lang="en",
                        model_kinds=mg.EN_SET_KINDS) == []


def test_a_one_word_name_after_a_name_field_label_passes():
    text = "Registration form\nFirst Name: Quillara\nCity: Dunbrook"
    s, e = _find(text, "Quillara")
    kept = mg.merge_ner(text, [(s, e, "PERSON", "urchade:person", 0.7)], lang="en")
    assert [text[m.start:m.end] for m in kept] == ["Quillara"]
    plain = "We met Quillara today."
    s, e = _find(plain, "Quillara")
    assert mg.merge_ner(plain, [(s, e, "PERSON", "urchade:person", 0.7)], lang="en") == []


def test_a_voted_one_word_name_passes_and_an_ordinary_word_does_not():
    text = "Thanks again, Quillara wrote back."
    s, e = _find(text, "Quillara")
    spans = [(s, e, "PERSON", "knowledgator:name", 0.8)]
    votes = {(s, e): frozenset({"knowledgator", "urchade"})}
    assert mg.merge_ner(text, spans, lang="en", votes=votes) == []  # the default keeps the old guard
    kept = mg.merge_ner(text, spans, lang="en", votes=votes, vote_one_word_min=0.6, en_set=True)
    assert [text[m.start:m.end] for m in kept] == ["Quillara"]
    assert mg.merge_ner(text, spans, lang="en", votes={(s, e): frozenset({"urchade"})}, vote_one_word_min=0.6,
                        en_set=True) == []
    word = "The Harvest wrote back."
    s, e = _find(word, "Harvest")
    assert mg.merge_ner(word, [(s, e, "PERSON", "knowledgator:name", 0.9)], lang="en",
                        votes={(s, e): frozenset({"knowledgator", "urchade"})}, vote_one_word_min=0.6,
                        en_set=True) == []


def test_a_team_name_of_ordinary_words_is_no_company_of_the_english_set():
    text = "The numbers came from Sales before Friday. Marrowfield Sales Ltd also wrote; Kestrevale paid the client."
    a = _find(text, "Sales")
    b = _find(text, "Kestrevale")
    spans = [(a[0], a[1], "ORG", "urchade:organization", 0.9), (b[0], b[1], "ORG", "urchade:organization", 0.9)]
    kept = {text[m.start:m.end] for m in mg.merge_ner(text, spans, lang="en", en_set=True)}
    assert kept == {"Kestrevale"}  # "Sales" is an ordinary English word with no company cue
    # the multilingual model keeps its old guard (a bare preposition is a cue there)
    old = {text[m.start:m.end] for m in mg.merge_ner(text, spans, lang="en")}
    assert "Sales" in old


def test_court_formations_and_court_acronyms_found_by_the_set_stay_readable(fake_set):
    fake_set([("Grand Chamber", "ORG", "urchade:organization", 0.9, ("knowledgator", "urchade")),
              ("EAT", "ORG", "urchade:organization", 0.9, ("knowledgator", "urchade")),
              ("Halvorne Mutual", "ORG", "urchade:organization", 0.9, ("knowledgator", "urchade"))])
    m = Masker(MemoryStore(locale="en"), locale="en", language="en")
    r = m.mask("The Employment Appeal Tribunal (“EAT”) dismissed the appeal of Halvorne Mutual. The case was "
               "then referred to the Grand Chamber. The EAT had found no error.")
    assert "Grand Chamber" in r.text and r.text.count("EAT") == 2, r.text
    assert "Halvorne" not in r.text, r.text


def test_a_lower_case_function_word_after_a_name_is_no_legal_form():
    text = "I sent the question to the VP, Global Partnerships as a skip level. Fjordvik Shipping AS replied."
    a = _find(text, "Global Partnerships")
    b = _find(text, "Fjordvik Shipping")
    spans = [(a[0], a[1], "ORG", "urchade:organization", 0.8), (b[0], b[1], "ORG", "urchade:organization", 0.8)]
    kept = {text[m.start:m.end] for m in mg.merge_ner(text, spans, lang="en", en_set=True)}
    assert kept == {"Fjordvik Shipping"}


def test_a_department_of_ordinary_words_is_no_company_of_the_english_set_even_when_repeated():
    # round 3 review fix N06: two votes confirm a company of ordinary words only with a cue ("from")
    text = ("The enquiry reached Sales Operations by email. Please copy Sales Operations again. "
            "The offer from Bright Path Foods stands. Bright Path Foods paid.")
    spans = []
    for needle in ("Sales Operations", "Bright Path Foods"):
        for nth in (0, 1):
            s, e = _find(text, needle, nth)
            spans.append((s, e, "ORG", "urchade:organization", 0.95))
    votes = {(s, e): frozenset({"knowledgator", "urchade"}) for s, e, *_x in spans}
    kept = {text[m.start:m.end] for m in mg.merge_ner(text, spans, lang="en", en_set=True, votes=votes)}
    assert kept == {"Bright Path Foods"}


def test_an_address_find_of_the_english_set_takes_the_number_town_and_postcode_that_touch_it():
    cases = [("Send it to Palmerita Road 8955, Tracy. Thanks.", "Palmerita Road", "Palmerita Road 8955, Tracy"),
             ("Write to 9 Quarry Wynd, Dunbrook ZZ9 9ZZ today.", "9 Quarry Wynd", "9 Quarry Wynd, Dunbrook ZZ9 9ZZ"),
             ("We met at 12 Main Street, and then on 3 March 2026 we left.", "12 Main Street", "12 Main Street")]
    for text, find, want in cases:
        s, e = _find(text, find)
        kept = mg.merge_ner(text, [(s, e, "ADDRESS", "urchade:full address", 0.9)], lang="en",
                            model_kinds=mg.EN_SET_KINDS, en_set=True)
        assert [text[m.start:m.end] for m in kept] == [want], text
        old = mg.merge_ner(text, [(s, e, "ADDRESS", "urchade:full address", 0.9)], lang="en",
                           model_kinds=mg.EN_SET_KINDS)
        assert [text[m.start:m.end] for m in old] == [find]  # the multilingual model path is unchanged


def test_a_sure_two_word_person_of_the_english_set_gets_the_sure_signal():
    text = "Statement of Oswin Threlkeld, signed."
    s, e = _find(text, "Oswin Threlkeld")
    sure = mg.merge_ner(text, [(s, e, "PERSON", "urchade:person", 0.95)], lang="en", en_set=True, sure_min=0.9)
    unsure = mg.merge_ner(text, [(s, e, "PERSON", "urchade:person", 0.85)], lang="en", en_set=True, sure_min=0.9)
    assert mg.SIGNAL_SURE in sure[0].signals and mg.SIGNAL_SURE not in unsure[0].signals
    one = "Signed: Threlkeld"
    s, e = _find(one, "Threlkeld")
    found = mg.merge_ner(one, [(s, e, "PERSON", "urchade:person", 0.99)], lang="en", en_set=True, sure_min=0.9)
    assert all(mg.SIGNAL_SURE not in m.signals for m in found)  # one word is never sure on its own


def test_identity_number_shapes():
    for v in ("GL6436566", "7YKNHT4PDA", "3178283744912837274", "168-487-0957", "046.33.1679", "QX41-7720-55"):
        assert ne.id_shaped(v), v
    for v in ("12/03/2026", "2026-11-28", "2026", "ABC", "Smith", "1214", "V3S 6Y8", "CPR 3.4", "1942/08"):
        assert not ne.id_shaped(v), v


def test_a_value_shaped_like_an_identity_number_is_an_identity_number_whatever_the_label():
    text = "Please bring your ZQ7730418 and your card."
    found = {K.key: [], U.key: [_ms(text, "ZQ7730418", "phone number", 0.75)]}
    out = ne.combine(text, found, ne.MEMBERS)
    assert [(text[o.start:o.end], o.kind) for o in out] == [("ZQ7730418", "ID_CODE")]


def test_postcodes_outward_parts_and_the_zip_word():
    text = "Postal code: T0J. Also ZIP 246734 and NG22 for the depot; route B12 is closed."
    spans = [(*_find(text, "T0J"), "ADDRESS", "urchade:postal code", 0.95),
             (*_find(text, "ZIP 246734"), "ADDRESS", "urchade:postal code", 0.9),
             (*_find(text, "NG22"), "ADDRESS", "knowledgator:location zip", 0.8)]
    kept = {text[m.start:m.end] for m in mg.merge_ner(text, spans, lang="en", model_kinds=mg.EN_SET_KINDS,
                                                      en_set=True)}
    assert kept == {"T0J", "246734", "NG22"}


def test_a_sure_one_word_person_mid_sentence_passes_only_with_the_option():
    text = "The parcel reached Ziman yesterday afternoon."
    s, e = _find(text, "Ziman")
    spans = [(s, e, "PERSON", "urchade:person", 0.95)]
    assert mg.merge_ner(text, spans, lang="en", en_set=True) == []
    kept = mg.merge_ner(text, spans, lang="en", en_set=True, one_word_sure_min=0.9)
    assert [text[m.start:m.end] for m in kept] == ["Ziman"]
    head = "Ziman signed for the parcel."
    s, e = _find(head, "Ziman")
    assert mg.merge_ner(head, [(s, e, "PERSON", "urchade:person", 0.95)], lang="en", en_set=True,
                        one_word_sure_min=0.9) == []  # a capital at the start of a sentence says nothing


def test_a_model_address_widens_the_address_of_a_detector_to_the_town_and_postcode(fake_set):
    text = "Please send the deed to 174 Kettlewick Lancaster Road, Benicia 99999-0001 before Friday."
    fake_set([("174 Kettlewick Lancaster Road, Benicia 99999-0001", "ADDRESS", "urchade:full address", 0.6,
               ("urchade",))])
    m = Masker(MemoryStore(locale="en"), locale="en", language="en")
    r = m.mask(text)
    assert "Benicia" not in r.text and "99999" not in r.text and "Kettlewick" not in r.text, r.text
    assert r.text.count("ADDRESS_") == 1, r.text


def test_a_workspace_record_reference_is_no_identity_number_of_the_english_set():
    text = "See AUD-CRM-2025-002214 and FY25-IF-019; passport GL6436566; claim KB-2026-999999."
    spans = [(*_find(text, v), "ID_CODE", "knowledgator:passport number", 0.9)
             for v in ("AUD-CRM-2025-002214", "FY25-IF-019", "GL6436566", "KB-2026-999999")]
    kept = {text[m.start:m.end] for m in mg.merge_ner(text, spans, lang="en", model_kinds=mg.EN_SET_KINDS,
                                                      en_set=True)}
    assert kept == {"GL6436566", "KB-2026-999999"}


def test_eu_act_numbers_and_ecli_found_by_the_set_stay_readable(fake_set):
    fake_set([("2006/126/EC", "ID_CODE", "urchade:driver licence", 0.9, ("urchade",)),
              ("ECLI:EU:C:2026:812", "ID_CODE", "urchade:booking number", 0.9, ("urchade",)),
              ("Harvane Logistics Oy", "ORG", "urchade:company", 0.9, ("knowledgator_base", "urchade"))])
    m = Masker(MemoryStore(locale="en"), locale="en", language="en")
    r = m.mask("Under Directive 2006/126/EC (ECLI:EU:C:2026:812 applied) the licence of Harvane Logistics Oy "
               "was renewed by the authority.")
    assert "Directive 2006/126/EC" in r.text, r.text  # (the ECLI is the rules' business: their detector masks it)
    assert "Harvane" not in r.text, r.text


def test_a_model_address_replaces_a_street_name_the_rules_read_as_a_name(fake_set):
    text = "The registered office is at Quillmerestraat 61 , 2030 Antwerp , Belgium and it trades there."
    fake_set([("Quillmerestraat 61 , 2030 Antwerp , Belgium", "ADDRESS", "urchade:full address", 0.7,
               ("urchade",))])
    m = Masker(MemoryStore(locale="en"), locale="en", language="en")
    r = m.mask(text)
    assert "Quillmerestraat" not in r.text and "2030" not in r.text and "Antwerp" not in r.text, r.text
    assert "PERSON_" not in r.text and "COMPANY_" not in r.text, r.text
    # a person before an address keeps its own code (a comma, no house number after the name)
    text2 = "Write to Oswin Threlkeld, 12 Quarry Wynd, 99999 Dunbrook today."
    fake_set([("Oswin Threlkeld, 12 Quarry Wynd, 99999 Dunbrook", "ADDRESS", "urchade:full address", 0.7,
               ("urchade",))])
    r2 = Masker(MemoryStore(locale="en"), locale="en", language="en").mask(text2)
    assert "PERSON_A" in r2.text and "Threlkeld" not in r2.text, r2.text


def test_eu_bodies_and_member_state_courts_found_by_the_set_stay_readable(fake_set):
    finds = [("European Medicines Agency ( EMA", "ORG", "urchade:organization", 0.9, ("knowledgator_base", "urchade")),
             ("Consiglio di Stato", "ORG", "urchade:organization", 0.9, ("urchade",)),
             ("Amtsgericht Düsseldorf", "ORG", "urchade:organization", 0.9, ("urchade",)),
             ("Directorate-General for Competition", "ORG", "urchade:organization", 0.9, ("urchade",)),
             ("Quillvane Pharma GmbH", "ORG", "urchade:company", 0.95, ("knowledgator_base", "urchade"))]
    fake_set(finds)
    m = Masker(MemoryStore(locale="en"), locale="en", language="en")
    text = ("The European Medicines Agency ( EMA ) and the Directorate-General for Competition heard Quillvane Pharma "
            "GmbH. The Consiglio di Stato and the Amtsgericht Düsseldorf were seised. The European Union acted.")
    r = m.mask(text)
    for kept in ("European Medicines Agency", "Consiglio di Stato", "Amtsgericht Düsseldorf",
                 "Directorate-General for Competition", "European Union"):
        assert kept in r.text, (kept, r.text)
    assert "Quillvane" not in r.text, r.text


def test_customs_codes_are_no_identity_numbers_of_the_english_set():
    text = "Parts falling within CN code 8708 70 10 15 were imported; card 3178283744912837274 was used."
    a = _find(text, "8708 70 10 15")
    b = _find(text, "3178283744912837274")
    spans = [(a[0], a[1], "ID_CODE", "urchade:booking number", 0.8), (b[0], b[1], "ID_CODE", "urchade:booking number", 0.8)]
    kept = {text[m.start:m.end] for m in mg.merge_ner(text, spans, lang="en", model_kinds=mg.EN_SET_KINDS,
                                                      en_set=True)}
    assert kept == {"3178283744912837274"}


def test_an_initial_before_a_name_the_rules_read_joins_the_name_of_the_english_set():
    text = "Agent for the applicant: M. Quintanar Velloso, abogado."
    s, e = _find(text, "M. Quintanar Velloso")
    rs, re_ = _find(text, "Quintanar Velloso")
    kept = mg.merge_ner(text, [(s, e, "PERSON", "urchade:person", 0.95)], rule_spans=[(rs, re_, "PERSON")],
                        lang="en", en_set=True)
    assert [text[m.start:m.end] for m in kept] == ["M. Quintanar Velloso"]
    assert mg.merge_ner(text, [(s, e, "PERSON", "urchade:person", 0.95)], rule_spans=[(rs, re_, "PERSON")],
                        lang="en") == []  # the multilingual path keeps the rule span alone


def test_a_foreign_company_name_ending_in_lower_case_before_its_legal_form_is_kept():
    text = "The supplier Hradlecka ocel a.s. sold the plant; the Quillmore independent review followed."
    a = _find(text, "Hradlecka ocel")
    b = _find(text, "Quillmore independent")
    spans = [(a[0], a[1], "ORG", "urchade:company", 0.9), (b[0], b[1], "ORG", "urchade:company", 0.9)]
    kept = {text[m.start:m.end] for m in mg.merge_ner(text, spans, lang="en", en_set=True)}
    assert kept == {"Hradlecka ocel"}


# ---------------------------------------------------------------------------
# Round 3, step 2: table cells, rare-word companies, voted one-word companies, greetings, sure name extensions
# ---------------------------------------------------------------------------


class _PostOnly(ne.GlinerMember):
    """A member with no model: only its kinds, for ``_post``."""

    def __init__(self, member):  # noqa: D107 - no model is loaded
        self.member = member
        self.key = member.key
        self.kinds = member.label_kinds()


def test_a_member_find_stops_at_a_table_cell_sign_and_a_line_break():
    post = _PostOnly(U)._post
    phone = next(label for label, kind in U.labels if kind == "PHONE")
    person = next(label for label, kind in U.labels if kind == "PERSON")
    address = next(label for label, kind in U.labels if kind == "ADDRESS")
    row = "| ops@quillan.test | 01632 960 001 | 7310245566 |"
    s, e = _find(row, "01632 960 001 | 7310245566")
    got = post(row, [ne.MemberSpan(s, e, phone, 0.8)])
    assert [row[g.start:g.end] for g in got] == ["01632 960 001", "7310245566"]
    assert all(g.label == phone and g.score == 0.8 for g in got)
    sign = "Regards,\nOrla Penvarrow\nQuillan Lettings"
    s, e = _find(sign, "Orla Penvarrow\nQuillan")
    assert [sign[g.start:g.end] for g in post(sign, [ne.MemberSpan(s, e, person, 0.9)])] == ["Orla Penvarrow",
                                                                                            "Quillan"]
    letter = "To: 9 Quarry Wynd\nDunbrook ZZ9 9ZZ"
    s, e = _find(letter, "9 Quarry Wynd\nDunbrook ZZ9 9ZZ")
    assert [letter[g.start:g.end] for g in post(letter, [ne.MemberSpan(s, e, address, 0.9)])] == [
        "9 Quarry Wynd\nDunbrook ZZ9 9ZZ"]  # an address keeps its lines


def test_a_voted_company_with_a_rare_first_word_may_hold_ordinary_words():
    # "larkspur" is a word of the public dictionary and no ordinary word of the base lists; "head" is ordinary
    text = "The proofs came from Larkspur Print Works on Monday. Copy Head Office Works too."
    a = _find(text, "Larkspur Print Works")
    b = _find(text, "Head Office Works")
    spans = [(a[0], a[1], "ORG", "urchade:organization", 0.9), (b[0], b[1], "ORG", "urchade:organization", 0.9)]
    two = {(x[0], x[1]): frozenset({"knowledgator_base", "urchade_v3"}) for x in spans}
    kept = {text[m.start:m.end] for m in mg.merge_ner(text, spans, lang="en", en_set=True, votes=two)}
    assert kept == {"Larkspur Print Works"}
    one = {(x[0], x[1]): frozenset({"urchade_v3"}) for x in spans}
    assert mg.merge_ner(text, spans, lang="en", en_set=True, votes=one) == []  # one model is no evidence
    # the multilingual path is unchanged: "Larkspur" is no word of its lists, so the name passes without votes
    assert {text[m.start:m.end] for m in mg.merge_ner(text, spans, lang="en")} == {"Larkspur Print Works"}
    # a determiner before the phrase (a defined term) and a public body head word keep the old guard
    for t, n in (("The buyer takes over the Larkspur Business at closing.", "Larkspur Business"),
                 ("Counsel came from Larkspur Office for the State.", "Larkspur Office")):
        a = _find(t, n)
        sp = [(a[0], a[1], "ORG", "urchade:organization", 0.95)]
        assert mg.merge_ner(t, sp, lang="en", en_set=True,
                            votes={(a[0], a[1]): frozenset({"knowledgator_base", "urchade_v3"})}) == [], t


def test_a_voted_one_word_company_of_the_english_set_passes_at_the_vote_score():
    text = "Ask Quarvelle about the invoice."
    s, e = _find(text, "Quarvelle")
    spans = [(s, e, "ORG", "urchade:organization", 0.65)]
    two = {(s, e): frozenset({"knowledgator_base", "urchade_v3"})}
    kept = mg.merge_ner(text, spans, lang="en", en_set=True, votes=two, vote_one_word_min=0.6)
    assert [text[m.start:m.end] for m in kept] == ["Quarvelle"]
    assert mg.merge_ner(text, spans, lang="en", en_set=True, votes={(s, e): frozenset({"urchade_v3"})},
                        vote_one_word_min=0.6) == []
    assert mg.merge_ner(text, spans, lang="en", votes=two, vote_one_word_min=0.6) == []  # multilingual path


def test_a_lower_case_given_name_after_a_greeting_passes_when_two_sure_models_agree():
    text = "hey henrietta, the file is ready. ok so henrietta it is."
    a = _find(text, "henrietta")
    b = _find(text, "henrietta", 1)
    spans = [(a[0], a[1], "PERSON", "urchade:person", 0.99), (b[0], b[1], "PERSON", "urchade:person", 0.99)]
    two = {(x[0], x[1]): frozenset({"knowledgator_base", "urchade_v3"}) for x in spans}
    kept = [text[m.start:m.end] for m in mg.merge_ner(text, spans, lang="en", en_set=True, votes=two,
                                                       one_word_sure_min=0.9)]
    assert kept == ["henrietta"]  # the first one only: "so" is no greeting
    assert mg.merge_ner(text, spans, lang="en", en_set=True, one_word_sure_min=0.9,
                        votes={(x[0], x[1]): frozenset({"urchade_v3"}) for x in spans}) == []
    assert mg.merge_ner(text, spans, lang="en", votes=two, one_word_sure_min=0.9) == []


def test_a_sure_voted_person_extends_a_rule_name_over_a_given_name_that_is_a_word():
    text = "Minutes taken by Wren Halloway at the meeting."
    s, e = _find(text, "Wren Halloway")
    rs, re_ = _find(text, "Halloway")
    spans = [(s, e, "PERSON", "urchade:person", 0.99)]
    two = {(s, e): frozenset({"knowledgator_base", "urchade_v3"})}
    kept = mg.merge_ner(text, spans, [(rs, re_, "PERSON")], lang="en", en_set=True, votes=two, sure_min=0.9)
    assert [(text[m.start:m.end], m.origin) for m in kept] == [("Wren Halloway", "rule+ner")]
    weak = mg.merge_ner(text, [(s, e, "PERSON", "urchade:person", 0.8)], [(rs, re_, "PERSON")], lang="en",
                        en_set=True, votes=two, sure_min=0.9)
    assert weak == []  # under the sure score the rule name stays alone
    old = mg.merge_ner(text, spans, [(rs, re_, "PERSON")], lang="en", votes=two, sure_min=0.9)
    assert old == []  # the multilingual path is unchanged


def test_a_dotted_legal_form_at_the_end_of_a_model_company_stays_readable():
    cases = [("Qvarnel Revisio S.à r.l.", "Qvarnel Revisio"), ("Brzelkow Trade sp. z o.o.", "Brzelkow Trade"),
             ("Hradecka dopravni kancelar a.s.", "Hradecka dopravni kancelar"), ("Vostrel Autodily s.r.o.",
                                                                                 "Vostrel Autodily")]
    for name, core in cases:
        text = f"The aid was granted to {name} in 2026."
        s, e = _find(text, name)
        kept = mg.merge_ner(text, [(s, e, "ORG", "urchade:organization", 0.95)], lang="en", en_set=True,
                            model_kinds=mg.EN_SET_KINDS, votes={(s, e): frozenset({"knowledgator_base", "urchade_v3"})})
        assert [text[m.start:m.end] for m in kept] == [core], name
    # English words in lower case before the form are no company name
    text = "The aid was granted to Brzelkow and the new trade a.s. in 2026."
    s, e = _find(text, "Brzelkow and the new trade a.s.")
    assert mg.merge_ner(text, [(s, e, "ORG", "urchade:organization", 0.95)], lang="en", en_set=True,
                        model_kinds=mg.EN_SET_KINDS, votes={(s, e): frozenset({"knowledgator_base", "urchade_v3"})}) == []


def test_a_team_before_a_rule_company_does_not_extend_it():
    text = "Deal owner: Orla Penvarrow, Payments Partnerships, Quillstone - and Quillstone Logistics Ltd paid."
    a = _find(text, "Payments Partnerships, Quillstone")
    r = _find(text, "Quillstone")
    b = _find(text, "Quillstone Logistics")
    r2 = _find(text, "Quillstone", 1)
    spans = [(a[0], a[1], "ORG", "urchade:organization", 0.6), (b[0], b[1], "ORG", "urchade:organization", 0.9)]
    rules = [(r[0], r[1], "ORG"), (r2[0], r2[1], "ORG")]
    kept = {text[m.start:m.end] for m in mg.merge_ner(text, spans, rules, lang="en", en_set=True)}
    assert "Payments Partnerships, Quillstone" not in kept
    assert "Quillstone Logistics" not in kept  # "Logistics" is a department word: the rule company stays alone


def _two(*spans):
    return {(a, b): frozenset({"knowledgator_base", "urchade_v3"}) for a, b, *_x in spans}


def test_defined_terms_and_public_institutions_of_ordinary_words_are_no_company_of_the_english_set():
    text = ("The farm belongs to the Partnership. The Partnership's land includes the Freehold Field. "
            "She was seen at University Hospital Leeds. Copy Harrowgate Freight on it.")
    spans = []
    for needle, nth in (("Partnership", 0), ("Partnership", 1), ("Freehold Field", 0),
                        ("University Hospital Leeds", 0), ("Harrowgate Freight", 0)):
        a, b = _find(text, needle, nth)
        spans.append((a, b, "ORG", "urchade:organization", 0.9))
    kept = {text[m.start:m.end] for m in mg.merge_ner(text, spans, lang="en", en_set=True, votes=_two(*spans),
                                                      model_kinds=mg.EN_SET_KINDS)}
    assert kept == {"Harrowgate Freight"}


def test_a_practice_group_of_a_law_firm_is_a_department():
    text = "Our Agriculture & Estates team will advise. Private Client will draft the will."
    spans = [(*_find(text, "Agriculture & Estates"), "ORG", "urchade:organization", 0.9),
             (*_find(text, "Private Client"), "ORG", "urchade:organization", 0.9)]
    assert mg.merge_ner(text, spans, lang="en", en_set=True, votes=_two(*spans), model_kinds=mg.EN_SET_KINDS) == []


def test_identity_numbers_of_the_english_set_follow_the_rules_of_the_number():
    text = ("SSN 943-07-2618 and SSN 512-48-3317; NI QF 41 77 08 D and NI AB 12 34 56 C; plan 401(k); "
            "New York driver license no. 418 227 093.")
    spans = [(*_find(text, v), "ID_CODE", "urchade:identity card number", 0.9)
             for v in ("943-07-2618", "512-48-3317", "QF 41 77 08 D", "AB 12 34 56 C", "401(k",
                       "New York driver license no. 418 227 093")]
    kept = [text[m.start:m.end] for m in mg.merge_ner(text, spans, lang="en", en_set=True, votes=_two(*spans),
                                                      model_kinds=mg.EN_SET_KINDS)]
    assert kept == ["512-48-3317", "AB 12 34 56 C", "418 227 093"]


def test_a_make_after_its_year_is_no_company_of_the_english_set():
    text = "She drove a 2019 Quarvelle to the depot; Quarvelle wrote back."
    a = _find(text, "Quarvelle")
    b = _find(text, "Quarvelle", 1)
    spans = [(*a, "ORG", "urchade:organization", 0.9), (*b, "ORG", "urchade:organization", 0.9)]
    kept = [(m.start, m.end) for m in mg.merge_ner(text, spans, lang="en", en_set=True, votes=_two(*spans),
                                                   vote_one_word_min=0.6)]
    assert kept == [b]


def test_a_possessive_confirms_a_one_word_company_without_a_determiner_before_it():
    text = "Conduit's platform failed. The Partnership's land was sold."
    a = _find(text, "Conduit")
    b = _find(text, "Partnership")
    spans = [(*a, "ORG", "urchade:organization", 0.9), (*b, "ORG", "urchade:organization", 0.9)]
    kept = [text[m.start:m.end] for m in mg.merge_ner(text, spans, lang="en", en_set=True, votes=_two(*spans))]
    assert kept == ["Conduit"]


def test_reserved_insurance_prefixes_sections_and_references_are_no_identity_numbers_of_the_english_set():
    text = ("NI TN 47 19 82 B, NI BG 38 72 15, NI AB 12 34 56; claim under s.47B ERA 1996 and s 213.758; "
            "file CR-INV-5521; passport R1234567; card S 1234567.")
    vals = ("TN 47 19 82 B", "BG 38 72 15", "AB 12 34 56", "s.47B ERA 1996", "s 213.758", "CR-INV-5521", "R1234567",
            "S 1234567")
    spans = [(*_find(text, v), "ID_CODE", "urchade:identity card number", 0.9) for v in vals]
    kept = [text[m.start:m.end] for m in mg.merge_ner(text, spans, lang="en", en_set=True, votes=_two(*spans),
                                                      model_kinds=mg.EN_SET_KINDS)]
    assert kept == ["AB 12 34 56", "R1234567", "S 1234567"]


def test_a_member_find_stops_at_a_column_gap():
    post = _PostOnly(U)._post
    person = next(label for label, kind in U.labels if kind == "PERSON")
    row = "Codicil     Orla Penvarrow"
    s, e = 0, len(row)
    assert [row[g.start:g.end] for g in post(row, [ne.MemberSpan(s, e, person, 0.9)])] == ["Codicil",
                                                                                          "Orla Penvarrow"]


def test_legal_documents_divisions_rooms_and_parcel_labels_are_no_names_or_addresses_of_the_english_set(fake_set):
    fake_set([("Codicil", "PERSON", "urchade:person", 0.96, ("knowledgator_base", "urchade_v3")),
              ("Subchapter V", "ORG", "urchade:organization", 0.8, ("knowledgator_base", "urchade_v3")),
              ("Quillan Brevard", "PERSON", "urchade:person", 0.99, ("knowledgator_base", "urchade_v3"))])
    m = Masker(MemoryStore(locale="en"), locale="en", language="en")
    r = m.mask("The Codicil was signed by Quillan Brevard. The debtor elected Subchapter V of chapter 11.")
    assert "Codicil" in r.text and "Subchapter V" in r.text and "Brevard" not in r.text, r.text
    text = "Meet at the NY office, conference room 9B. Ship to 13870 Quarry Hollow Road, Auburn, CA 95602, parcel 22."
    a = _find(text, "NY office, conference room 9B")
    b = _find(text, "13870 Quarry Hollow Road, Auburn, CA 95602, parcel 22")
    spans = [(*a, "ADDRESS", "urchade:full address", 0.8), (*b, "ADDRESS", "urchade:full address", 0.9)]
    kept = [text[x.start:x.end] for x in mg.merge_ner(text, spans, lang="en", en_set=True, votes=_two(*spans),
                                                      model_kinds=mg.EN_SET_KINDS)]
    assert kept == ["13870 Quarry Hollow Road, Auburn, CA 95602"]
    ein = "EIN 08-2219047 and EIN 46-2219047."
    spans = [(*_find(ein, v), "ID_CODE", "knowledgator:tax number", 0.9) for v in ("08-2219047", "46-2219047")]
    assert [ein[x.start:x.end] for x in mg.merge_ner(ein, spans, lang="en", en_set=True, votes=_two(*spans),
                                                     model_kinds=mg.EN_SET_KINDS)] == ["46-2219047"]


def test_no_town_after_a_postcode_no_rank_in_a_name_and_no_list_of_parties_for_the_english_set():
    text = "Ship to 13870 Quarry Hollow Road, Auburn, CA 95602, Assessor Parcel No 1 of the lot."
    a = _find(text, "13870 Quarry Hollow Road, Auburn, CA 95602")
    kept = [text[x.start:x.end] for x in mg.merge_ner(text, [(*a, "ADDRESS", "urchade:full address", 0.9)],
                                                      lang="en", en_set=True, model_kinds=mg.EN_SET_KINDS)]
    assert kept == ["13870 Quarry Hollow Road, Auburn, CA 95602"]
    text = "Served by Deputy Quillan Brevard today."
    s, e = _find(text, "Deputy Quillan Brevard")
    r = _find(text, "Quillan Brevard")
    kept = mg.merge_ner(text, [(s, e, "PERSON", "urchade:person", 0.99)], [(r[0], r[1], "PERSON")], lang="en",
                        en_set=True, votes={(s, e): frozenset({"knowledgator_base", "urchade_v3"})}, sure_min=0.9)
    assert kept == []  # the rank stays readable; the rule name stays alone
    text = "The claims of Cascabel, Granite Hollow and the Estate of Harrowgate were joined."
    a = _find(text, "Cascabel, Granite Hollow and the Estate of Harrowgate")
    assert mg.merge_ner(text, [(*a, "ORG", "urchade:organization", 0.9)], lang="en", en_set=True,
                        votes=_two((*a,)), model_kinds=mg.EN_SET_KINDS) == []


def test_job_titles_funding_rounds_and_known_teams_are_no_companies_of_the_english_set():
    text = "Ask the Regional VP of Sales. The Series B closed. Revenue Management agreed; Revenue Management again."
    spans = [(*_find(text, v, n), "ORG", "urchade:organization", 0.9)
             for v, n in (("Regional VP of Sales", 0), ("Series B", 0), ("Revenue Management", 0),
                          ("Revenue Management", 1))]
    kept = mg.merge_ner(text, spans, lang="en", en_set=True, votes=_two(*spans), model_kinds=mg.EN_SET_KINDS,
                        known_values=[("ORG", "Revenue Management")])
    assert kept == []  # a known team is still a team for the English set


def test_a_local_fine_tune_takes_the_place_of_its_base_member_only_when_it_is_on_disk(tmp_path, monkeypatch):
    monkeypatch.setenv("RAGBASE_SHIELD_MODELS_DIR", str(tmp_path))
    monkeypatch.setattr(nr, "_importable", lambda name: True)
    _fake_snapshot(tmp_path, nr.MODELS["knowledgator_base"])
    _fake_snapshot(tmp_path, nr.MODELS["urchade"])
    assert [m.key for m in ne.active_members()] == [m.key for m in ne.MEMBERS]
    assert ne.installed()
    _fake_snapshot(tmp_path, ne.LOCAL_MODELS["knowledgator_base_ft"])
    keys = [m.key for m in ne.active_members()]
    assert keys[0] == "knowledgator_ft" and keys[1:] == [m.key for m in ne.MEMBERS][1:]
    assert ne.installed()
    release = nr.MODELS["knowledgator_base_ft2"]
    manifest = tuple((name, 1, digest) for name, _size, digest in release.files)
    monkeypatch.setitem(nr.MODELS, release.key, replace(release, files=manifest))
    snap = _fake_snapshot(tmp_path, release)
    for name, _size, _digest in manifest:
        (snap / name).write_bytes(b"x")
    assert ne.active_members()[0].key == "knowledgator_ft2"  # the later stage first
    monkeypatch.setenv("RAGBASE_SHIELD_NER_EN_LOCAL", "off")
    assert [m.key for m in ne.active_members()] == [m.key for m in ne.MEMBERS]
    # the local model is never offered for download nor listed with the downloadable models
    assert "knowledgator_base_ft" not in nr.MODELS
    with pytest.raises(ValueError):
        nr._download_keys("knowledgator_base_ft")


def test_a_grown_address_keeps_the_label_of_its_longest_find_not_of_its_postcode():
    text = "Deliver to Range Road 105 1242, Langton (Q0B) by noon."
    found = {K.key: [_ms(text, "Q0B", "location zip", 0.99)],
             U.key: [_ms(text, "Range Road 105 1242, Langton (Q0B)", "full address", 0.8)]}
    out = ne.combine(text, found, ne.MEMBERS)
    assert [(text[o.start:o.end], o.label.split(":", 1)[1]) for o in out] == [
        ("Range Road 105 1242, Langton (Q0B)", "full address")]


def test_a_model_address_is_cut_at_its_label_words_and_dashes():
    text = "Our office at 393 Quarvel Road, Dunbrook – ZIP 422203 and building number 1422 on Hindlip Lane."
    a = _find(text, "393 Quarvel Road, Dunbrook – ZIP 422203")
    spans = [(*a, "ADDRESS", "urchade:full address", 0.95), (*_find(text, "1422"), "ADDRESS", "knowledgator:location street", 0.95)]
    kept = [text[m.start:m.end] for m in mg.merge_ner(text, spans, lang="en", en_set=True, model_kinds=mg.EN_SET_KINDS,
                                                      votes=_two(*spans))]
    assert "ZIP" not in " ".join(kept) and "–" not in " ".join(kept)
    assert "1422" in kept and any(k.startswith("393 Quarvel Road") for k in kept) and "422203" in kept


def test_label_words_around_model_values_and_function_teams_stay_readable_for_the_english_set():
    text = "Send it to Quarvel Road No. 775, Dunbrook, ZIP 422203 now. The HR Team will call 0161 496 0000 so I wait."
    spans = [(*_find(text, "Quarvel Road No. 775, Dunbrook"), "ADDRESS", "urchade:full address", 0.95),
             (*_find(text, "HR Team"), "ORG", "urchade:organization", 0.95),
             (*_find(text, "0161 496 0000 so I"), "PHONE", "urchade:phone number", 0.95)]
    kept = [text[m.start:m.end] for m in mg.merge_ner(text, spans, lang="en", en_set=True, model_kinds=mg.EN_SET_KINDS,
                                                      votes=_two(*spans))]
    joined = " | ".join(kept)
    assert "No." not in joined and "ZIP" not in joined and "HR Team" not in joined and " so" not in joined, kept
    assert "0161 496 0000" in kept and any(k.startswith("775") for k in kept)


def _one(*spans):
    return {(a, b): frozenset({"knowledgator_base"}) for a, b, *_x in spans}


def _merged(text, spans, votes, rules=(), struct=()):
    return [(text[m.start:m.end], m.kind, m.origin)
            for m in mg.merge_ner(text, spans, list(rules), list(struct), lang="en", en_set=True,
                                  model_kinds=mg.EN_SET_KINDS, votes=votes, **ne.MERGE_KW)]


def test_a_sure_model_address_replaces_the_street_and_town_names_the_rules_read():
    text = "Bring the samples to Quarvel Road 224 tomorrow, then to Hindlip Lane 642, Dunbrook Bishop's Orwin."
    a1, a2 = _find(text, "Quarvel Road 224"), _find(text, "Hindlip Lane 642, Dunbrook Bishop's Orwin")
    rules = [(*_find(text, "Quarvel Road"), "ORG"), (*_find(text, "Orwin"), "PERSON")]
    spans = [(*a1, "ADDRESS", "urchade:full address", 0.99), (*a2, "ADDRESS", "urchade:full address", 0.95)]
    out = _merged(text, spans, _two(*spans), rules)
    assert ("Quarvel Road 224", "ADDRESS", "ner") in out and ("Quarvel Road", "ORG", "supersede") in out, out
    # round 3 review fix N07: a name after a comma at the end of the address may be a person: the rules keep it,
    # and the address is kept around it
    assert ("Hindlip Lane 642, Dunbrook Bishop's", "ADDRESS", "ner") in out, out
    assert ("Orwin", "PERSON", "supersede") not in out, out
    # one member at an ordinary score is not sure: the rule name stays and the address goes
    solo = [(*a1, "ADDRESS", "urchade:full address", 0.9)]
    out1 = _merged(text, solo, _one(*solo), rules[:1])
    assert out1 == [], out1
    # a person before an address is no street: the rules keep the name
    text2 = "Write to Oswin Threlkeld, 12 Quarry Wynd, Dunbrook today."
    a3 = _find(text2, "Oswin Threlkeld, 12 Quarry Wynd, Dunbrook")
    out2 = _merged(text2, [(*a3, "ADDRESS", "urchade:full address", 0.99)], _two(a3),
                   [(*_find(text2, "Oswin Threlkeld"), "PERSON")])
    assert not any(o[2] == "supersede" for o in out2), out2


def test_a_sure_model_address_widens_a_detector_address_over_the_names_the_rules_read():
    text = "Ship it to 4450 Orwin Tower Road, Dunbrook 93555 by Friday."
    det = _find(text, "4450 Orwin Tower Road")
    model = _find(text, "4450 Orwin Tower Road, Dunbrook 93555")
    out = _merged(text, [(*model, "ADDRESS", "urchade:full address", 0.99)], _two(model),
                  [(*_find(text, "Orwin Tower"), "PERSON")], [(*det, "ADDRESS")])
    assert ("4450 Orwin Tower Road, Dunbrook 93555", "ADDRESS", "extend") in out, out


def test_a_list_of_postcodes_gives_one_find_per_postcode_and_a_room_stays_readable():
    text = "Postcodes: DN3 3EH, DN3 3EQ. Location: Conference Room, 2166 Bury New Road, Norwich (e.g., Range Road 2093)."
    p = _find(text, "DN3 3EH, DN3 3EQ")
    r = _find(text, "Conference Room, 2166 Bury New Road, Norwich")
    g = _find(text, "e.g., Range Road 2093")
    spans = [(*p, "ADDRESS", "knowledgator:location zip", 0.99), (*r, "ADDRESS", "urchade:full address", 0.95),
             (*g, "ADDRESS", "urchade:full address", 0.95)]
    kept = [o[0] for o in _merged(text, spans, _two(*spans))]
    assert "DN3 3EH" in kept and "DN3 3EQ" in kept, kept
    assert "2166 Bury New Road, Norwich" in kept and not any("Conference" in k or "e.g" in k for k in kept), kept
    # a list of plain numbers is no list of postcodes
    t2 = "The counts were 2935, 3630 this week."
    n = _find(t2, "2935, 3630")
    assert mg._postcode_list(t2, *n) == []


def test_roles_before_a_model_person_stay_readable_and_a_sure_name_may_hold_a_stop_word():
    text = "Chef Vetsa Chiyo cooked. Pres Aman Mehrudin Terlien Be Kascho spoke. Dean Orwin Threlkeld came."
    spans = [(*_find(text, "Chef Vetsa Chiyo"), "PERSON", "knowledgator:name", 0.99),
             (*_find(text, "Aman Mehrudin Terlien Be Kascho"), "PERSON", "knowledgator:name", 0.99)]
    kept = [o[0] for o in _merged(text, spans, _two(*spans))]
    assert "Vetsa Chiyo" in kept and "Aman Mehrudin Terlien Be Kascho" in kept, kept
    # a role word that is also a given name stays a part of the name
    d = _find(text, "Dean Orwin Threlkeld")
    assert mg._cut_role_lead(text, *d, mg.lists_for_set("en")) == d[0]
    one = [(*_find(text, "Aman Mehrudin Terlien Be Kascho"), "PERSON", "knowledgator:name", 0.99)]
    assert _merged(text, one, _one(*one)) == []  # not sure without a second model


def test_a_team_of_ordinary_words_and_department_words_is_no_company_of_the_english_set():
    text = "Join the Collaboration Hub and the Linguistic Innovation Lab this week."
    spans = [(*_find(text, "Collaboration Hub"), "ORG", "urchade:organization", 0.97),
             (*_find(text, "Linguistic Innovation Lab"), "ORG", "urchade:organization", 0.97)]
    assert _merged(text, spans, _one(*spans)) == []


def test_the_members_read_literal_escapes_of_exported_text_as_spaces():
    text = 'Kind regards,\\nDiana-Cristina Orwin\\n\\n"Kflay: hi" C:\\new\\test.txt'
    view = ne.model_view(text)
    assert len(view) == len(text) and "\\nDiana" not in view and "  Diana-Cristina" in view
    assert "C:\\new\\test.txt" in view  # a path keeps its backslashes
    assert ne.model_view("no escape here") == "no escape here"


def test_public_reference_numbers_are_no_identity_numbers_and_a_letter_code_needs_a_sure_model():
    text = "See case AT.40873, CELEX 32016R0679 and CAS 7732-18-5. Write NCDOU9LHLX down. Then QZXVTRWPLM."
    refs = [(*_find(text, v), "ID_CODE", "knowledgator:id card number", 0.9)
            for v in ("AT.40873", "32016R0679", "7732-18-5")]
    assert _merged(text, refs, _one(*refs)) == []
    # round 3 review fix N21: a code of capitals needs two models (or a label word), never one model alone
    one_digit = [(*_find(text, "NCDOU9LHLX"), "ID_CODE", "knowledgator:id card number", 0.7)]
    assert _merged(text, one_digit, _one(*one_digit)) == []
    assert [o[0] for o in _merged(text, one_digit, _two(*one_digit))] == ["NCDOU9LHLX"]
    letters = [(*_find(text, "QZXVTRWPLM"), "ID_CODE", "knowledgator:id card number", 0.7)]
    assert _merged(text, letters, _one(*letters)) == []
    letters_sure = [(*_find(text, "QZXVTRWPLM"), "ID_CODE", "knowledgator:id card number", 0.9)]
    assert _merged(text, letters_sure, _one(*letters_sure)) == []
    assert [o[0] for o in _merged(text, letters_sure, _two(*letters_sure))] == ["QZXVTRWPLM"]
