"""v0.4.5 merge repair after the hostile review of the merged engine (ATTACK.md, 19 Nov 2026).

B1: a unit at the end of a street part ("Ste 2200", "Fl 12") no longer cuts the street off.

Every name, street, town and code is invented (UK postcodes in the unused ZZ inward range).
"""
from __future__ import annotations

import pytest

from ragbase_shield.engine import Masker, MemoryStore


def _masker(lang: str = "en") -> Masker:
    return Masker(MemoryStore(locale=lang), locale=lang, use_ner=False, language=lang)


def _spans(text: str):
    r = _masker().mask(text)
    return r, [(s.kind, text[s.start:s.end]) for s in r.spans]


# --- B1: a unit after the street ------------------------------------------------------------------------------------

@pytest.mark.parametrize("text, addr", [
    ("Office: 240 W Larkin Dr Ste 1800, Chicago IL 60601.", "240 W Larkin Dr Ste 1800, Chicago IL 60601"),
    ("Office: 1 Harbor Pl Fl 9, Nashville TN 37201.", "1 Harbor Pl Fl 9, Nashville TN 37201"),
    ("Office: 615 N Orchard Ave Ste 1100, Chicago IL 60610.", "615 N Orchard Ave Ste 1100, Chicago IL 60610"),
])
def test_b1_unit_after_street_keeps_the_whole_address(text, addr):
    r, spans = _spans(text)
    assert spans == [("ADDRESS", addr)]


def test_b1_unit_alone_still_masked():
    _, spans = _spans("Deliver to Suite 400, Dallas, TX 75201 by noon.")
    assert spans == [("ADDRESS", "Suite 400, Dallas, TX 75201")]


# --- B2: "<number> <court word> Court" inside a postcode address ---------------------------------------------------

@pytest.mark.parametrize("text, addr", [
    ("Write to 22 Chancery Court, Leeds LS1 4ZZ please.", "22 Chancery Court, Leeds LS1 4ZZ"),
    ("Write to 5 Crown Court, Wakefield WF1 2ZZ please.", "5 Crown Court, Wakefield WF1 2ZZ"),
    ("Write to 3 Appeal Court, Bath BA1 1ZZ please.", "3 Appeal Court, Bath BA1 1ZZ"),
])
def test_b2_numbered_court_building_in_a_postcode_address(text, addr):
    _, spans = _spans(text)
    assert spans == [("ADDRESS", addr)]


@pytest.mark.parametrize("text, kept", [
    ("Following [2014] UKSC 13 Crown Court, Leeds LS1 4ZZ heard it.", "UKSC 13 Crown Court"),
    ("See Schedule 2 Crown Court, Leeds LS1 4ZZ for the list.", "Schedule 2 Crown Court"),
])
def test_b2_citation_and_legal_unit_still_refused(text, kept):
    r, _ = _spans(text)
    assert kept in r.text


def test_b2_court_outside_an_address_stays_readable():
    r, spans = _spans("The appeal was heard by 3 High Court judges in May.")
    assert spans == []


# --- S5: street, unit and town with no comma before the state -----------------------------------------------------

@pytest.mark.parametrize("text, addr", [
    ("Office: 88 Quarry St Suite 300 San Mateo CA 94401.", "88 Quarry St Suite 300 San Mateo CA 94401"),
    ("Mail it to 12 Birch Rd Apt 4B Springfield IL 62704 today.", "12 Birch Rd Apt 4B Springfield IL 62704"),
])
def test_s5_street_unit_town_without_comma_is_one_address(text, addr):
    _, spans = _spans(text)
    assert spans == [("ADDRESS", addr)]


def test_s5_text_before_a_state_without_a_street_is_not_taken():
    r, spans = _spans("We met the team Suite 300 Review CA 94401 last week.")
    assert not [v for k, v in spans if k == "ADDRESS" and "team" in v]


# --- S1: a building name whole or not at all -----------------------------------------------------------------------

def test_s1_building_name_not_cut_after_a_capitalised_word():
    text = ("Logistics & Operations — Maple Grove Distribution Center, 820 Willow Bend Drive, Suite 4, "
            "Maple Grove, MN 55369")
    _, spans = _spans(text)
    addr = [v for k, v in spans if k == "ADDRESS"]
    assert len(addr) == 1
    assert addr[0].startswith(("Maple Grove Distribution Center", "820 Willow"))


def test_s1_building_name_after_a_lower_case_word_still_read():
    _, spans = _spans("Contact the owners of Kestrel House, 4 Mill Lane, Ludlow SY8 1ZZ.")
    assert ("ADDRESS", "Kestrel House, 4 Mill Lane, Ludlow SY8 1ZZ") in spans


# --- people: S2, B5 ------------------------------------------------------------------------------------------------

def _dossier(*texts: str) -> list:
    m = _masker()
    return [m.mask(t) for t in texts]


def test_s2_sentence_start_verb_before_a_known_surname_is_not_a_given_name():
    text = ("Priya Quarshie-Dunmore leads the deal. Next step: Loop Quarshie-Dunmore into the check-in. Loop the legal team "
            "in later. Base Quarshie-Dunmore on the pricing.")
    r, spans = _spans(text)
    vals = [v for k, v in spans if k == "PERSON"]
    assert "Loop Quarshie-Dunmore" not in vals and "Base Quarshie-Dunmore" not in vals and "Loop" not in vals
    assert "Loop the legal team" in r.text
    assert vals.count("Quarshie-Dunmore") == 2


def test_s2_real_given_name_at_sentence_start_still_joins_the_surname():
    _, spans = _spans("Priya Quarshie-Dunmore leads the deal. Ffion Quarshie-Dunmore joined later.")
    assert ("PERSON", "Ffion Quarshie-Dunmore") in spans


def test_b5_nickname_in_quotes_between_given_name_and_surname():
    r1, r2 = _dossier(
        "Kofi Ashworth-Pell leads the review. Do not abbreviate to Kofi. Trails Ashworth-Pell by 28 points.",
        "Shadowing begins with Daniel 'Dan T' Ashworth-Pell (dan.ap@example.test) next week.")
    t2 = "Shadowing begins with Daniel 'Dan T' Ashworth-Pell (dan.ap@example.test) next week."
    vals2 = [t2[s.start:s.end] for s in r2.spans]
    assert not [v for v in vals2 if "'" in v]
    assert "Ashworth-Pell" in vals2
    assert "Trails" in r1.text


def test_b5_quote_ends_an_initial_of_a_known_person():
    t2 = "Shadowing begins with Daniel 'Dan T' Ashworth-Pell (dan.ap@example.test) next week."
    _r1, r2 = _dossier("Tomasz Ashworth-Pell leads the review.", t2)
    vals2 = [t2[s.start:s.end] for s in r2.spans]
    assert "T' Ashworth-Pell" not in vals2
    assert "Ashworth-Pell" in vals2


def test_s3_lower_case_first_name_gets_the_code_of_the_same_first_name_alone():
    text = ("From: Ezra Quellwood-Barnes <eqb@firm.example>\nTo: client\n\nThanks for the call.\n\nEzra\n"
            "Ezra Quellwood-Barnes\n\n-----Forwarded message-----\nTo: Ezra <eqb@firm.example>\nSubject: question\n\n"
            "hi ezra - quick one. can you call me tomorrow?\n")
    r = _masker().mask(text)
    codes = {}
    out, shift = r.text, 0
    import re
    for s in sorted(r.spans, key=lambda s: s.start):
        m = re.compile(r"[A-Z]+_[A-Z0-9]+").match(out, s.start + shift)
        shift += len(m.group()) - (s.end - s.start)
        codes.setdefault(text[s.start:s.end], set()).add(m.group())
    assert codes["ezra"] == codes["Ezra"]
    assert len(codes["Ezra"]) == 1


# --- S4: the [broad] first names hold no English word, surname-like word or place ----------------------------------

def test_s4_no_broad_first_name_is_a_common_word_whitelist_word_or_place():
    import re

    from ragbase_shield.engine import detectors as det
    from ragbase_shield.engine.lexicon import read_sections
    from ragbase_shield.engine.normalize import fold_word

    broad = {line.split("\t")[0].strip() for line in read_sections("en_first_names.txt")["broad"]}
    banned = {"metro", "ties", "indie"}
    for fname in ("en_common_words.txt", "en_whitelist.txt"):
        for lines in read_sections(fname).values():
            for line in lines:
                banned.update(fold_word(w) for w in re.split(r"[ \t]+", line) if w)
    banned.update(fold_word(w) for s in det._US_STATE_NAMES for w in s.split())
    assert sorted(broad & banned) == []


@pytest.mark.parametrize("text, kept", [
    ("Our NY Metro team will call you.", "NY Metro"),
    ("Metro Boston sales were up.", "Metro Boston"),
])
def test_s4_broad_words_are_not_first_names(text, kept):
    r, spans = _spans(text)
    assert kept in r.text


def test_s4_bank_name_with_a_surname_word_is_not_a_person():
    r, spans = _spans("Our bank is Wells Fargo Commercial Banking. Commercial terms apply.")
    assert not [v for k, v in spans if k == "PERSON"]


# --- B4: the faster given-name search finds the same pairs as the old pattern -----------------------------------

def test_b4_surname_first_search_gives_the_same_pairs_as_the_old_pattern():
    import random
    import re

    from ragbase_shield.engine import en_people as enp

    surnames = ["Quarshie-Dunmore", "Treloar", "Ashworth", "Van Pelt", "Lee"]
    words = ["Orsolwen", "Ann", "x.Ann", "9Ann", "@Ann", "Mary-Jo", "the", "Loop", "ANN", "O'Neil", "Ann\t", "and"]
    rnd = random.Random(5)
    persons = enp.people([("Priya " + s, None, False) for s in surnames])
    from ragbase_shield.engine import locale as lc

    b = lc.bundle("en")
    kept = [" ".join(p.surname) for p in persons if enp._surname_kind(p.surname, b)]
    forms = sorted(set(kept) | {f.upper() for f in kept}, key=len, reverse=True)
    old = re.compile(r"(?<![\w'’\-.@/])([^\W\d_][\w'’\-]*)[ \t]+(" + "|".join(re.escape(f) for f in forms)
                     + r")(?![\w'’\-@])")
    seen = []
    enp_given_ok = enp.given_word_ok
    try:
        enp.given_word_ok = lambda word, b: seen.append(word) or False  # record the pairs the search proposes
        for _ in range(300):
            text = " ".join(rnd.choice(words + surnames) for _ in range(rnd.randint(2, 12)))
            seen.clear()
            enp.names_before_surname(text, persons, blocked=lambda s, e: False, covered=lambda s, e: False)
            expect = [m.group(1) for m in old.finditer(text)
                      if not (m.group(1).isupper() != m.group(2).isupper()
                              or (not m.group(1).isupper() and m.group(2).isupper()))]
            assert seen == expect, text
    finally:
        enp.given_word_ok = enp_given_ok


def test_s2_a_given_name_in_an_email_address_is_no_lower_case_word():
    text = ("Please send the forms to Ms Quellwood.\n\nKind regards,\nPerpetua Quellwood\n"
            "perpetua.quellwood@example.test\n")
    _, spans = _spans(text)
    assert ("PERSON", "Perpetua Quellwood") in spans
