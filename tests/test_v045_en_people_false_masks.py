"""v0.4.5, English person names, kind (e): false person masks removed.

- "a.m." and "p.m." after a time are not the dotted initials of a known person: in English text the last check of
  the masker (the canary, ``Masker.scan``) keeps the capitals rule for initials, as the masking pass does;
- a word after a phone number ("..., if anything") is not a person: it came from a street read as a person ("Lon y
  Garn", see the particle rule) whose initials the canary then found in lower case;
- a first name alone after a house number ("7 Lon") is not a person.

Invented data only.
"""
from __future__ import annotations

from ragbase_shield.engine import Masker, MemoryStore


def _masker(lang: str = "en") -> Masker:
    return Masker(MemoryStore(locale=lang), locale=lang, use_ner=False)


def test_am_pm_after_a_time_is_not_initials_in_the_canary():
    m = _masker()
    m.mask("The chief executive, Anselm van der Moorcroft, called on Monday. Prudence Marwood joined later.")
    t = "The meeting ran from 10:00 a.m. to 11:25 a.m. and ended at 4.30 p.m. on Tuesday."
    assert not [s for s in m.scan(t) if s.kind == "PERSON"]
    assert m.mask(t).text == t


def test_capital_initials_are_still_found_by_the_canary():
    m = _masker()
    m.mask("The chief executive, Anselm van der Moorcroft, called on Monday.")
    t = "Approved by A. M. on Tuesday."
    assert [s for s in m.scan(t) if s.kind == "PERSON"]


def test_word_after_a_phone_is_not_a_person():
    m = _masker()
    m.mask("Mr and Mrs ap Gwynfor\nTy Hir\n7 Lon y Felindre\nLlanfyllin\n")
    t = "Please call me on my mobile, 07700 900555, if anything is unclear. Lifts are at 9 a.m. daily."
    assert not [s for s in m.scan(t) if s.kind == "PERSON"]
    assert "if anything" in m.mask(t).text


def test_first_name_after_a_house_number_is_not_a_person():
    m = _masker()
    r = m.mask("Ty Hir\n7 Lon y Felindre\nLlanfyllin\n")
    assert not [s for s in r.spans if s.kind == "PERSON"]


def test_french_canary_unchanged_for_initials():
    m = _masker("fr")
    m.mask("Maître Anatole Marchetti représente la société Quillfern SAS.")
    t = "Approuvé par A. M. le 3 mai 2026."
    assert [s for s in m.scan(t) if s.kind == "PERSON"]
