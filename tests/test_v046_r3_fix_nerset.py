"""0.4.6 (round 3, review fixes of group "nerset"): engine/ner_en.py and engine/en_model_legal.py.

Items of HUB_REVIEW_TRIAGE.md: N02 (a dropped label is no identity number), N05 (one text at a time in the loaded
set, a failed load is tried again, the user's hub cache variable comes back), N13 (a body word is the head of a
public body's name), N15 (a prompt of plain personal-data labels), N16 (votes before length, clusters over every
overlap, number kinds agree), N23 (the ensemble rule reads the real text), N24 (a find in a short window overlap),
N27 (a division before a name), N28 (one loaded set).

No model is loaded: fake members stand in for GLiNER. Invented data only (invented people, firms, streets).
"""
from __future__ import annotations

import os
import threading
import time

import pytest

from ragbase_shield.engine import en_model_legal as eml
from ragbase_shield.engine import ner_en as ne

K = ne.CANDIDATES["knowledgator_base"]
U = ne.CANDIDATES["urchade"]
PAIR = (K, U)


def _find(text: str, needle: str, nth: int = 0) -> tuple[int, int]:
    i = -1
    for _ in range(nth + 1):
        i = text.index(needle, i + 1)
    return i, i + len(needle)


def _ms(text, needle, label, score, nth=0):
    s, e = _find(text, needle, nth)
    return ne.MemberSpan(s, e, label, score)


def _got(text, out):
    return [(text[o.start:o.end], o.kind) for o in out]


# ---------------------------------------------------------------------------
# N02: a find of a dropped label is never a candidate, whatever the shape of its value
# ---------------------------------------------------------------------------


def test_n02_a_dropped_label_with_the_shape_of_an_identity_number_is_no_candidate():
    text = "The standard QX41772055 applies and the sum is 10 000 000."
    found = {K.key: [_ms(text, "QX41772055", "medical code", 0.95), _ms(text, "10 000 000", "money", 0.95)],
             U.key: []}
    assert ne.combine(text, found, PAIR) == []


def test_n02_control_a_kept_label_with_the_shape_of_an_identity_number_is_still_an_identity_number():
    text = "Please bring your ZQ7730418 and your card."
    found = {K.key: [], U.key: [_ms(text, "ZQ7730418", "phone number", 0.75)]}
    assert _got(text, ne.combine(text, found, PAIR)) == [("ZQ7730418", "ID_CODE")]
    found = {K.key: [_ms(text, "ZQ7730418", "passport number", 0.9)], U.key: []}
    assert _got(text, ne.combine(text, found, PAIR)) == [("ZQ7730418", "ID_CODE")]


# ---------------------------------------------------------------------------
# N16: the ensemble rule
# ---------------------------------------------------------------------------


def test_n16_two_finds_of_one_value_vote_together_with_many_finds_between_them():
    names = ["Avel Brenn", "Cato Dray", "Edda Finch", "Garo Hale", "Isla Jorn", "Kell Lund", "Mira Noll",
             "Odo Pryce", "Runa Sorrel", "Tam Ulrich"]
    text = "Flat 2, care of " + ", ".join(names) + ", 14 Quarry Wynd, Dunbrook"
    whole = (0, len(text))
    found = {K.key: [ne.MemberSpan(whole[0], whole[1], "location address", 0.35)]
             + [_ms(text, n, "name", 0.4) for n in names],
             U.key: [_ms(text, "14 Quarry Wynd, Dunbrook", "full address", 0.35)]}
    out = ne.combine(text, found, PAIR)
    addr = [o for o in out if o.kind == "ADDRESS"]
    # the two address finds are one candidate with two votes (each alone is under its solo score)
    assert addr and addr[0].votes == frozenset({K.key, U.key}), out
    assert any(text[o.start:o.end].endswith("14 Quarry Wynd, Dunbrook") for o in addr), _got(text, out)


def test_n16_a_two_vote_name_is_not_removed_by_a_longer_one_vote_address_and_the_rest_stays_masked():
    text = "Send it care of Oswin Threlkeld, 14 Quarry Wynd, Dunbrook today."
    found = {K.key: [_ms(text, "Oswin Threlkeld", "name", 0.45)],
             U.key: [_ms(text, "Oswin Threlkeld", "person", 0.45),
                     _ms(text, "Oswin Threlkeld, 14 Quarry Wynd, Dunbrook", "full address", 0.5)]}
    out = ne.combine(text, found, PAIR)
    assert _got(text, out) == [("Oswin Threlkeld", "PERSON"), ("14 Quarry Wynd, Dunbrook", "ADDRESS")]
    assert out[0].votes == frozenset({K.key, U.key})


def test_n16_control_candidates_never_overlap_and_a_lone_address_is_kept_whole():
    text = "Send it to 14 Quarry Wynd, Dunbrook today."
    found = {K.key: [], U.key: [_ms(text, "14 Quarry Wynd, Dunbrook", "full address", 0.9)]}
    assert _got(text, ne.combine(text, found, PAIR)) == [("14 Quarry Wynd, Dunbrook", "ADDRESS")]
    text = "Brackwater Thorne Analytics LLP of Kettlewick Lane"
    found = {K.key: [_ms(text, "Brackwater Thorne Analytics LLP", "organization", 0.9),
                     _ms(text, "Brackwater Thorne", "name", 0.9)],
             U.key: [_ms(text, "Kettlewick Lane", "full address", 0.9)]}
    out = ne.combine(text, found, PAIR)
    for a, b in zip(out, out[1:]):
        assert a.end <= b.start


def test_n16_an_account_number_read_as_an_identity_number_by_the_other_member_is_one_value_with_two_votes():
    text = "Pay into 4081 7810 0999 1000 4312 by Friday."
    v = "4081 7810 0999 1000 4312"
    found = {K.key: [_ms(text, v, "account number", 0.45)], U.key: [_ms(text, v, "identity card number", 0.32)]}
    out = ne.combine(text, found, PAIR)
    assert [text[o.start:o.end] for o in out] == [v] and out[0].votes == frozenset({K.key, U.key})
    # control: one member alone under its solo score is no candidate
    assert ne.combine(text, {K.key: [_ms(text, v, "account number", 0.45)], U.key: []}, PAIR) == []


def test_n16_a_second_name_of_a_group_is_not_lost_with_the_first():
    text = "Signed by Maren Voss and Tobin Hale for the firm."
    found = {K.key: [_ms(text, "Maren Voss", "name", 0.95), _ms(text, "Tobin Hale", "name", 0.9)],
             U.key: [_ms(text, "Maren Voss and Tobin Hale", "organization", 0.45)]}
    assert _got(text, ne.combine(text, found, PAIR)) == [("Maren Voss", "PERSON"), ("Tobin Hale", "PERSON")]


def test_n16_control_a_vote_needs_an_overlap_at_the_find_itself():
    # a chain: the name overlaps a company find of the same member, which overlaps a company find of the other
    # member; the name itself has one vote and is under its solo score
    text = "Halden Pruett Marlowe Kessing Trading wrote."
    found = {K.key: [_ms(text, "Halden Pruett", "name", 0.4), _ms(text, "Pruett Marlowe Kessing", "organization", 0.45)],
             U.key: [_ms(text, "Kessing Trading", "company", 0.45)]}
    out = ne.combine(text, found, PAIR)
    assert all(o.kind == "ORG" for o in out) and len(out) == 1, _got(text, out)
    assert out[0].votes == frozenset({K.key, U.key})


# Repair (N16): a sure find never loses a part to a find in its middle, or a part too short to be masked alone


def _street_word_case(text, address, word):
    """A sure address of one member; both members also read one street word as a name, each under its solo score."""
    return {K.key: [_ms(text, address, "location address", 0.9), _ms(text, word, "name", 0.35)],
            U.key: [_ms(text, word, "person", 0.35)]}


_STREET_WORD_FORMS = [
    ("3 Kessly, Orvelby", "Kessly"), ("14 Kessly Grange, Orvelby", "Kessly"), ("9 Tamberlin, Upper Brisk", "Tamberlin"),
    ("14 Brisk Kessly, Orvelby", "Kessly"), ("Haus 4, Kessly Hof, Orvelby", "Kessly"),
    ("Flat 2, 7 Vantrell Wynd, Orvelby", "Vantrell"), ("14 Kessly", "Kessly"), ("Kessly 3", "Kessly")]


@pytest.mark.parametrize("address,word", _STREET_WORD_FORMS)
def test_n16_repair_a_two_vote_street_word_does_not_cut_a_sure_address(address, word):
    text = "Please deliver the parcel to " + address + " in May."
    out = ne.combine(text, _street_word_case(text, address, word), PAIR)
    assert _got(text, out) == [(address, "ADDRESS")]


def test_n16_repair_a_second_label_on_a_part_of_a_number_does_not_cut_its_first_group():
    text = "The rent goes to account 12 4081 7810 0999 each month."
    found = {K.key: [_ms(text, "12 4081 7810 0999", "account number", 0.9),
                     _ms(text, "4081 7810 0999", "phone number", 0.35)],
             U.key: [_ms(text, "4081 7810 0999", "phone number", 0.35)]}
    out = ne.combine(text, found, PAIR)
    assert _got(text, out) == [("12 4081 7810 0999", "ACCOUNT_NUMBER")]


def test_n16_repair_a_part_with_a_digit_is_kept_at_any_length_when_the_better_find_goes_past_the_end():
    # the two-vote company starts inside the sure address and ends after it: the house number stays a candidate
    text = "Meet at 12 Quarry Wynd Dunbrook Holdings today."
    found = {K.key: [_ms(text, "12 Quarry Wynd", "location address", 0.9),
                     _ms(text, "Quarry Wynd Dunbrook Holdings", "organization", 0.45)],
             U.key: [_ms(text, "Quarry Wynd Dunbrook Holdings", "company", 0.45)]}
    out = ne.combine(text, found, PAIR)
    assert _got(text, out) == [("12", "ADDRESS"), ("Quarry Wynd Dunbrook Holdings", "ORG")]


def test_n16_repair_control_a_name_at_the_end_of_an_address_keeps_its_kind_and_the_rest_stays_masked():
    text = "Send it to 14 Quarry Wynd, Dunbrook, Oswin Threlkeld today."
    found = {K.key: [_ms(text, "Oswin Threlkeld", "name", 0.45)],
             U.key: [_ms(text, "Oswin Threlkeld", "person", 0.45),
                     _ms(text, "14 Quarry Wynd, Dunbrook, Oswin Threlkeld", "full address", 0.5)]}
    out = ne.combine(text, found, PAIR)
    assert _got(text, out) == [("14 Quarry Wynd, Dunbrook", "ADDRESS"), ("Oswin Threlkeld", "PERSON")]


class _FakeLoaded:
    """Stands in for one loaded member: fixed finds, placed in the text it reads."""

    def __init__(self, member, finds):
        self.key = member.key
        self.finds = finds  # [(surface, label, score)]

    def spans(self, view):
        out = []
        for surface, label, score in self.finds:
            i = view.find(surface)
            if i >= 0:
                out.append(ne.MemberSpan(i, i + len(surface), label, score))
        return out


@pytest.mark.parametrize("address,word", _STREET_WORD_FORMS[:6])
def test_n16_repair_through_the_masker_the_whole_address_stays_masked(address, word, monkeypatch):
    from ragbase_shield.engine import Masker, MemoryStore
    text = "Please deliver the parcel to " + address + " in May."
    ens = ne.Ensemble([_FakeLoaded(K, [(address, "location address", 0.9), (word, "name", 0.35)]),
                       _FakeLoaded(U, [(word, "person", 0.35)])], PAIR, ne.COMBINE)
    monkeypatch.setattr(ne, "installed", lambda: True)
    monkeypatch.setattr(ne, "load_ensemble", lambda: ens)
    masked = Masker(MemoryStore(locale="en"), locale="en", language="en").mask(text).text
    for token in address.replace(",", " ").split():
        assert token not in masked.replace("ADRESSE_1", "").replace("ADDRESS_1", ""), (token, masked)
    assert masked.startswith("Please deliver the parcel to ") and masked.endswith(" in May."), masked


def test_n16_repair_through_the_masker_the_whole_account_number_stays_masked(monkeypatch):
    from ragbase_shield.engine import Masker, MemoryStore
    text = "The rent goes to account 12 4081 7810 0999 each month."
    ens = ne.Ensemble([_FakeLoaded(K, [("12 4081 7810 0999", "account number", 0.9),
                                       ("4081 7810 0999", "phone number", 0.35)]),
                       _FakeLoaded(U, [("4081 7810 0999", "phone number", 0.35)])], PAIR, ne.COMBINE)
    monkeypatch.setattr(ne, "installed", lambda: True)
    monkeypatch.setattr(ne, "load_ensemble", lambda: ens)
    masked = Masker(MemoryStore(locale="en"), locale="en", language="en").mask(text).text
    assert not any(ch.isdigit() for ch in masked.replace("_1", "")), masked
    assert masked.startswith("The rent goes to account ") and masked.endswith(" each month."), masked


# ---------------------------------------------------------------------------
# N23: the rule reads the real text; N05: one text at a time
# ---------------------------------------------------------------------------


class _FakeLoaded:
    """A loaded member that finds fixed surfaces in the text it is given (the view)."""

    def __init__(self, member, finds, gate=None):
        self.key = member.key
        self.finds = finds  # [(surface in the view, label, score)]
        self.gate = gate

    def spans(self, view):
        if self.gate is not None:
            self.gate(view)
        out = []
        for surface, label, score in self.finds:
            i = view.find(surface)
            if i >= 0:
                out.append(ne.MemberSpan(i, i + len(surface), label, score))
        return out


def test_n23_no_town_joins_an_address_over_a_literal_escape():
    text = "Ship to 12 Quarry Wynd\\nDunbrook Hall is the name of the file."
    assert "\\n" in text and "\n" not in text
    ens = ne.Ensemble([_FakeLoaded(K, [("12 Quarry Wynd", "location address", 0.9), ("Dunbrook", "location city", 0.9)]),
                       _FakeLoaded(U, [])], PAIR, ne.COMBINE)
    assert _got(text, ens.run(text)) == [("12 Quarry Wynd", "ADDRESS")]
    # control: without an escape between them the town joins the address
    text2 = "Ship to 12 Quarry Wynd, Dunbrook by Friday."
    assert _got(text2, ens.run(text2)) == [("12 Quarry Wynd, Dunbrook", "ADDRESS")]


def test_n23_a_name_find_stops_at_a_literal_escape():
    text = "From: Oswin Threlkeld\\nBriony Pemberly wrote the note."
    ens = ne.Ensemble([_FakeLoaded(K, [("Oswin Threlkeld  Briony Pemberly", "name", 0.95)]), _FakeLoaded(U, [])],
                      PAIR, ne.COMBINE)
    assert _got(text, ens.run(text)) == [("Oswin Threlkeld", "PERSON"), ("Briony Pemberly", "PERSON")]


def test_n05_the_loaded_set_reads_one_text_at_a_time():
    state = {"now": 0, "max": 0}
    guard = threading.Lock()

    def gate(_view):
        with guard:
            state["now"] += 1
            state["max"] = max(state["max"], state["now"])
        time.sleep(0.05)
        with guard:
            state["now"] -= 1

    ens = ne.Ensemble([_FakeLoaded(K, [("Oswin Threlkeld", "name", 0.95)], gate), _FakeLoaded(U, [], gate)], PAIR,
                      ne.COMBINE)
    results = []
    threads = [threading.Thread(target=lambda: results.append(ens.run("Mr Oswin Threlkeld wrote."))) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert state["max"] == 1
    assert len(results) == 4 and all(len(r) == 1 for r in results)


# ---------------------------------------------------------------------------
# N05, N28: the load
# ---------------------------------------------------------------------------


@pytest.fixture
def fake_load(tmp_path, monkeypatch):
    """The load path of the English set with fake snapshots and a fake GLiNER member."""
    calls = {"n": 0, "fail": 0, "rev": "a" * 40, "env": []}

    def snapshot(key):
        p = tmp_path / ("models--x--" + key) / "snapshots" / calls["rev"]
        p.mkdir(parents=True, exist_ok=True)
        return p

    class FakeMember:
        def __init__(self, member, snap, *, cache_root=None):
            calls["n"] += 1
            calls["env"].append(os.environ.get("HF_HUB_CACHE"))
            if calls["fail"] > 0:
                calls["fail"] -= 1
                raise OSError("weights not readable")
            self.key = member.key

        def spans(self, view):
            return []

    monkeypatch.setattr(ne, "installed", lambda: True)
    monkeypatch.setattr(ne, "active_members", lambda: PAIR)
    monkeypatch.setattr(ne, "_snapshot", snapshot)
    monkeypatch.setattr(ne, "GlinerMember", FakeMember)
    for name in ("HF_HUB_OFFLINE", "HF_HUB_DISABLE_TELEMETRY", "TRANSFORMERS_OFFLINE", "TOKENIZERS_PARALLELISM",
                 "HF_HUB_DISABLE_IMPLICIT_TOKEN"):
        monkeypatch.setenv(name, "1")  # the load sets them: the test gives them back
    monkeypatch.delenv("HF_HOME", raising=False)
    monkeypatch.delenv("HF_HUB_CACHE", raising=False)
    ne.unload()
    yield calls
    ne.unload()


def test_n05_a_failed_load_is_tried_again_and_not_at_every_text(fake_load, monkeypatch):
    fake_load["fail"] = 1
    assert ne.load_ensemble() is None
    n = fake_load["n"]
    assert ne.load_ensemble() is None and fake_load["n"] == n  # not tried again at once
    monkeypatch.setattr(ne, "RETRY_SECONDS", 0.0)
    ens = ne.load_ensemble()
    assert ens is not None and fake_load["n"] > n  # the failure was not kept for the life of the process
    assert ne.load_ensemble() is ens


def test_n05_the_hub_cache_variable_of_the_user_comes_back(fake_load, monkeypatch):
    monkeypatch.setenv("HF_HUB_CACHE", "")
    assert ne.load_ensemble() is not None
    assert os.environ.get("HF_HUB_CACHE") == ""
    ne.unload()
    monkeypatch.delenv("HF_HUB_CACHE")
    assert ne.load_ensemble() is not None
    assert "HF_HUB_CACHE" not in os.environ
    assert any(v for v in fake_load["env"])  # control: the hint was set while a member loaded


def test_n28_a_new_snapshot_takes_the_place_of_the_loaded_set(fake_load):
    first = ne.load_ensemble()
    assert first is not None and len(ne._LOADED) == 1
    fake_load["rev"] = "b" * 40
    second = ne.load_ensemble()
    assert second is not None and second is not first
    assert len(ne._LOADED) == 1 and list(ne._LOADED.values()) == [second]


# ---------------------------------------------------------------------------
# N24: a find that starts in a short overlap is read from the window that holds it whole
# ---------------------------------------------------------------------------


class _WholeOnlyModel:
    """A fake GLiNER that finds a surface only in a window that holds it whole."""

    def __init__(self, surface, label="name", score=0.9):
        self.surface, self.label, self.score = surface, label, score

    def inference(self, texts, labels, threshold=0.5, flat_ner=True, batch_size=8):
        out = []
        for t in texts:
            i = t.find(self.surface)
            out.append([] if i < 0 else [{"start": i, "end": i + len(self.surface), "text": self.surface,
                                          "label": self.label, "score": self.score}])
        return out


def _member_with(model, member, words, overlap):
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


def test_n24_a_find_that_starts_in_a_short_overlap_is_read_from_the_later_window():
    words = ["w%d" % i for i in range(20)]
    words[7:11] = ["Halvard", "Quist", "Brennigan", "Sorrel"]  # words 7 to 10: over the end of the first window
    text = " ".join(words)
    gm = _member_with(_WholeOnlyModel("Halvard Quist Brennigan Sorrel"), K, words=10, overlap=4)
    assert [text[s.start:s.end] for s in gm.spans(text)] == ["Halvard Quist Brennigan Sorrel"]


def test_n24_cores_split_the_words_without_gap_and_a_long_overlap_is_cut_in_its_middle():
    offs = [(i * 6, i * 6 + 5) for i in range(1000)]
    wins = ne.word_windows(offs, [1] * 1000, words=256, overlap=48, budget=400)
    assert wins[0][3] == wins[1][2] == wins[1][0] + 24  # the middle of a 48-word overlap, as before
    for (a, b, ca, cb), (a2, b2, ca2, cb2) in zip(wins, wins[1:]):
        assert cb == ca2 and a2 <= ca2 <= b
    assert wins[0][2] == 0 and wins[-1][3] == 1000
    short = ne.word_windows(offs[:40], [1] * 40, words=10, overlap=4, budget=400)
    for (a, b, ca, cb), (a2, b2, ca2, cb2) in zip(short, short[1:]):
        assert cb == ca2 == a2  # a short overlap: the later window reads from its first word
    # the overlap falls under two words only when the last words and the next one do not fit in the budget
    costs = [1] * 30
    costs[9] = 7
    tight = ne.word_windows(offs[:30], costs, words=10, overlap=4, budget=8)
    for (a, b, _ca, _cb), (a2, _b2, _c, _d) in zip(tight, tight[1:]):
        back = b - a2
        assert back >= 2 or sum(costs[b - 2:b]) + costs[b] > 8


# ---------------------------------------------------------------------------
# N13: a body word is the head of a public body's name
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("surface", [
    "Varnholt Conseil", "Banque Quillon Sud", "AMT Group", "Amt Consulting", "Raad Brothers", "Sud Kessoway Freight",
    "Tribunal Consulting GmbH", "Corte Pharma SpA", "Gericht Software AG", "Quillvane Pharma GmbH",
    "European Property Fund", "European Tyre Fund", "European Merchant Bank", "European Dental Centre",
    "DG Partners", "Dg Solutions", "DG Capital Partners",
    # repair: party names in capitals
    "DG PARTNERS LIMITED", "DG HOLDINGS", "DG LTD", "DG KESSELY & CO", "DG KESSELY", "DG BRENVIK GROUP",
    "THE DG VANTRELL TRUST", "DG TRADE LIMITED"])
def test_n13_a_private_name_that_holds_a_body_word_is_no_public_body(surface):
    assert not eml.public_or_court_body(surface), surface
    text = "The buyer was " + surface + " at the time."
    s = text.index(surface)
    assert not eml.drop_model_find(text, s, s + len(surface), "ORG", [])


@pytest.mark.parametrize("surface", [
    "European Medicines Agency", "the European Commission", "European Central Bank", "European Investment Fund",
    "European Patent Office", "European Court of Auditors", "European Union", "EU Council",
    "European Public Prosecutor's Office", "Directorate-General for Competition", "DG COMP", "DG MOVE",
    "DG GROW", "DG ECFIN", "the DG COMP", "DG for Competition", "DIRECTORATE-GENERAL FOR COMPETITION",
    "European Commission, Directorate-General for Competition", "Consiglio di Stato", "Amtsgericht Düsseldorf",
    "Wojewódzki Sąd Administracyjny", "Kúria", "Sociale Verzekeringsbank", "Cour de cassation", "Conseil d'État",
    "Hof van Beroep", "Raad van State", "Tribunal Supremo", "Hoge Raad", "Tribunal Constitucional",
    "Corte di Cassazione", "Amt für Statistik", "Agenzia delle Entrate", "Vrhovni sud", "Curtea de Apel Cluj",
    "Bundesagentur für Arbeit"])
def test_n13_control_eu_bodies_and_member_state_courts_are_still_public_bodies(surface):
    assert eml.public_or_court_body(surface), surface


# ---------------------------------------------------------------------------
# N27: a division of a statute before a name
# ---------------------------------------------------------------------------


class _C:
    def __init__(self, start, end, kind):
        self.start, self.end, self.kind = start, end, kind


def test_n27_a_name_after_a_division_and_a_role_is_kept_without_the_division():
    text = "The court heard Chapter 11 Trustee Quillan Brevard on the motion."
    s, e = _find(text, "Chapter 11 Trustee Quillan Brevard")
    out = eml.filter_model_cands(text, [_C(s, e, "PERSON")], eml.legal_spans(text))
    assert [text[c.start:c.end] for c in out] == ["Quillan Brevard"]
    text = "See Title VII Coordinator Marisol Venn for the form."
    s, e = _find(text, "Title VII Coordinator Marisol Venn")
    out = eml.filter_model_cands(text, [_C(s, e, "PERSON")], eml.legal_spans(text))
    assert [text[c.start:c.end] for c in out] == ["Marisol Venn"]


@pytest.mark.parametrize("surface", ["Subchapter V", "Subchapter V of chapter 11", "Chapter 11", "Part 36 Offer",
                                     "Section 8 Housing Trust", "Title VII"])
def test_n27_control_a_division_without_a_name_is_still_dropped_whole(surface):
    text = "The debtor relied on " + surface + " in the motion."
    s, e = _find(text, surface)
    assert eml.filter_model_cands(text, [_C(s, e, "ORG")], []) == []


# ---------------------------------------------------------------------------
# N15: the prompt of the second member holds plain personal-data labels only
# ---------------------------------------------------------------------------


def test_n15_the_default_set_asks_plain_personal_data_labels_only():
    demo = {"work", "book", "actor", "character", "booking number", "personally identifiable information"}
    u = ne.MEMBERS[1]
    assert u.model_key == "urchade"
    labels = [label for label, _k in u.labels]
    assert not (demo & {x.lower() for x in labels}), labels
    assert len(labels) == len(set(labels))
    kinds = dict(u.labels)
    for needed in ("person", "company", "full address", "email", "phone number", "passport number"):
        assert kinds.get(needed), needed
    assert {k for k in kinds.values()} <= set(ne.EN_KINDS)  # no label is asked only to be dropped
