"""0.4.5 round 2, merge of the seven groups, point i: clashes found while merging (after points a to h).

i1. people and robust: two lists judged "is this lower-case word an ordinary English word?". The chat pair rule of
    people ("dave kettlewick from the depot": a lower-case first name and a word that is no English word) asked only
    the Shield word lists; robust brought the public dictionary that the last canary asks. After the merge the pair
    rule asks both, so "anyone else solid?" or "ask gus direct" makes no person, and the word does not spread to
    the formal prose of the same dossier ("has done solid work").
i2. precis and the speed rule: the legal spans of the Précis filter are read only for a model find, never in Rapide.
i3. robust and people: the word caches of the given-name test (people) and of the dictionary test (robust) hold
    words of the client texts; they are dropped after each mask call, as robust's other speed caches are.
i4. people and refs: an English letter reference with the typist's initials in lower case and a matter number
    ("Our ref: ABC/def/1234") is one reference, masked whole; the initials of the author keep their person code
    elsewhere in the text, and a reference with no number ("ABC/def") keeps the people rule.

Every name, number and word here is invented."""
from __future__ import annotations

import pytest

from ragbase_shield.engine import Masker, MemoryStore
from ragbase_shield.engine import en_cross_guard as cg
from ragbase_shield.engine import en_model_legal as eml
from ragbase_shield.engine import en_people_r2 as enr2


def _masker(store=None) -> Masker:
    return Masker(store or MemoryStore(locale="en"), locale="en", use_ner=False)


def _spans(text: str, store=None):
    r = _masker(store).mask(text)
    return r, [(s.kind, text[s.start:s.end]) for s in r.spans]


# --- i1. the pair rule of people asks the public dictionary of robust --------------------------------------------

@pytest.mark.parametrize("text", [
    "ok\nanyone else solid, on this one?\nthx",
    "hey\nask gus direct, he knows\ncheers",
    "hi\nwas it cyril transfer, or the bank?\nta",
])
def test_i1_a_first_name_and_an_ordinary_word_in_a_chat_make_no_person(text):
    r, spans = _spans(text)
    assert spans == [], spans
    assert r.text == text


@pytest.mark.parametrize("text, name", [
    ("hey all\nsorry, ned quarrendon from the yard here, call me\nthx", "ned quarrendon"),
    ("hi jo - otto pelliwray from HR here. can you send the form\nthx", "otto pelliwray"),
])
def test_i1_a_lower_case_name_that_is_no_english_word_is_still_masked(text, name):
    r, spans = _spans(text)
    assert ("PERSON", name) in spans, spans
    assert name not in r.text


def test_i1_the_word_does_not_spread_to_the_formal_prose_of_the_dossier():
    store = MemoryStore(locale="en")
    _masker(store).mask("ok\nanyone else solid, on this one?\nthx")
    r = _masker(store).mask("Ms Orlaith Venmore has done solid work on the analysis, and the plan is clear.")
    assert "has done solid work" in r.text, r.text
    assert "Orlaith" not in r.text and "Venmore" not in r.text


# --- i2. Rapide never reads the legal spans of the Précis filter ---------------------------------------------------

def test_i2_rapide_does_not_read_the_precis_legal_spans(monkeypatch):
    calls = []
    real = eml.legal_spans

    def counting(text):
        calls.append(len(text))
        return real(text)

    monkeypatch.setattr(eml, "legal_spans", counting)
    text = ("Ms Orlaith Venmore, the Claimant, relies on CPR 36.17 in the County Court at Leeds. Mr Venmore and "
            "Venmore Haulage Ltd agree. Under rule 3.4(2)(a) of the Civil Procedure Rules 1998 Ms Venmore asks.")
    r = _masker().mask(text)
    assert calls == []
    assert "Orlaith" not in r.text and "CPR 36.17" in r.text and "County Court at Leeds" in r.text


# --- i3. the word caches keep no client word after a mask call -----------------------------------------------------

@pytest.mark.parametrize("text, gone", [
    ("Ms Orlaith Venmore met Quillon Ashgrave on 3 May. Mr Ashgrave signed.", "Venmore"),
    ("hey all\nsorry, ned quarrendon from the yard here, call me\nanyone else solid, on this one?\nthx\n",
     "quarrendon"),
])
def test_i3_the_word_caches_of_people_and_robust_are_dropped_after_a_mask(text, gone):
    r = _masker().mask(text)
    assert gone not in r.text, r.text
    assert enr2._given_like_en.cache_info().currsize == 0
    assert cg.dictionary_word.cache_info().currsize == 0


def test_i3_the_output_is_the_same_with_warm_and_dropped_caches():
    text = "Ms Orlaith Venmore met Quillon Ashgrave.\nok\nanyone else solid, on this one?\nthx\n"
    a = _masker().mask(text).text
    enr2._given_like_en("Quillon")  # warm entries that a cleared cache would not hold
    cg.dictionary_word("solid")
    b = _masker().mask(text).text
    assert a == b


# --- i4. a letter reference with the typist's initials is one reference -------------------------------------------

@pytest.mark.parametrize("text, ref", [
    ("Our ref: RQV/kls/0412-17\nDear Sirs,\nWe write about the lease.\nYours faithfully\nRozenn Q. Velloway",
     "RQV/kls/0412-17"),
    ("Our Ref: JWD/ab/5518/2027. Your Ref: ZT/9981.\nJWD will call.\nJonquil W. Dunmarrow", "JWD/ab/5518/2027"),
    ("DX 52018 Harrogate\nOur ref: AB/cd/5518\nYour ref: none", "AB/cd/5518"),
])
def test_i4_a_letter_reference_with_typist_initials_is_masked_whole(text, ref):
    r, spans = _spans(text)
    assert ("CASE_REF", ref) in spans, spans
    assert ref not in r.text
    # no part of the reference stays readable next to a code (no half mask)
    for part in ref.replace("-", "/").split("/"):
        assert f"/{part}" not in r.text and f"{part}/" not in r.text, r.text


def test_i4_the_author_initials_keep_their_person_code_outside_the_reference():
    text = ("Our ref: RQV/kls/0412-17\nDear Sirs,\nRQV will call you on Monday.\nYours faithfully\n"
            "Rozenn Q. Velloway")
    r, spans = _spans(text)
    assert ("CASE_REF", "RQV/kls/0412-17") in spans
    assert ("PERSON", "RQV") in spans, spans
    codes = {w for w in r.text.split() if w.startswith("PERSON_")}
    assert len(codes) == 1, r.text  # the initials and the name share one code


def test_i4_a_reference_with_no_number_keeps_the_people_rule():
    text = "Our ref: TWQ/mbn\nYour ref: none\n\nDear Madam,\nTWQ will call you.\n"
    r, spans = _spans(text)
    assert [k for k, _ in spans if k == "CASE_REF"] == []
    assert ("PERSON", "TWQ") in spans and ("PERSON", "mbn") in spans, spans


@pytest.mark.parametrize("text", [
    "See rule 3.4/ab/12 of the rules.",
    "The ratio was 3/ab/4 in the draft.",
])
def test_i4_no_reference_without_a_reference_label(text):
    r, spans = _spans(text)
    assert [k for k, _ in spans if k == "CASE_REF"] == [], spans
