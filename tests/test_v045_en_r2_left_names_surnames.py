"""0.4.5 round 2 close-out (persons and organisations), point N2: frequent surnames have a surname role.

Round 2 (robust) took 26 frequent surnames out of the [broad] first names (a surname is no first name), and its
builder saw real people become readable ("We met Thompson <Surname>", "Hughes and Watson agreed", "Call Rogers
about the lease"), which round 1 masked. In place of a plain deletion, the frequent surnames of the public tables
(US Census Bureau 2010 and ONS England and Wales, list ``lexicon/en_surnames.txt``, without first names and English
words) name a person where English uses a surname alone for a person: before a verb of a person ("Evans signed"),
after a verb of contact ("Call Rogers", "Ask Dixon", "a letter from Simpson"), in a pair before such a verb
("Hughes and Watson agreed"), or as the first word of a two-word name ("Thompson Okafor-Lyle"). Never a place
("Dixon, IL", "Robinson Township", "in Holland"), never after a number ("three Rogers locations"), never inside a
company name. Invented people only.
"""
from __future__ import annotations

import pytest

from ragbase_shield.engine import Masker, MemoryStore, locale as lc


def _mask(text: str, lang: str = "en") -> str:
    return Masker(MemoryStore(locale=lang), locale=lang, use_ner=False).mask(text).text


@pytest.mark.parametrize("text, names", [
    ("We met Thompson Okafor-Lyle at the hearing.", ["Thompson", "Okafor-Lyle"]),
    ("Hughes and Watson agreed the figures.", ["Hughes", "Watson"]),
    ("Call Rogers about the lease.", ["Rogers"]),
    ("Evans signed the contract on Monday.", ["Evans"]),
    ("The letter from Simpson arrived late.", ["Simpson"]),
    ("Ask Dixon whether Sullivan agreed.", ["Dixon", "Sullivan"]),
    ("Reynolds Pallister is the witness.", ["Reynolds", "Pallister"]),
    ("On Friday Patel confirmed the figures and Okonedo replied.", ["Patel"]),
    ("Robinson and Clarke attended the meeting.", ["Robinson", "Clarke"]),
])
def test_frequent_surname_in_a_person_position_is_masked(text, names):
    out = _mask(text)
    for n in names:
        assert n not in out, out


@pytest.mark.parametrize("text, kept", [
    ("Dixon, IL has two gravel pits.", "Dixon"),
    ("We opened three Rogers locations last year.", "Rogers"),
    ("Robinson Township approved the plan.", "Robinson"),
    ("She moved to Holland in 2019.", "Holland"),
    ("The Watson report was filed in May.", "Watson"),
    ("JONES AND WATSON AGREED", "JONES"),
])
def test_frequent_surname_as_a_place_or_a_word_stays_readable(text, kept):
    out = _mask(text)
    assert kept in out, out


def test_company_named_after_surnames_stays_one_company():
    out = _mask("Hughes & Watson LLP agreed the fee. Jones Lang Holdings Ltd signed.")
    assert "PERSON" not in out, out


def test_surname_role_list_holds_no_first_name_and_no_english_word():
    b = lc.bundle("en")
    assert b.surname_role, "the list must load"
    for w in b.surname_role:
        assert w not in b.all_first_names, w
        assert w not in b.vocab and w not in b.common_words and w not in b.places, w


def test_french_text_keeps_the_french_rules():
    out = _mask("Maître Patel a signé l'acte. Evans est absent.", lang="fr")
    assert "Maître" in out
