"""v0.4.5, English person names, kind (e): false person masks removed.

- "a.m." and "p.m." after a time are not the dotted initials of a known person: in English text the last check of
  the masker (the canary, ``Masker.scan``) keeps the capitals rule for initials, as the masking pass does;
- a word after a phone number (", once through") is not a person: it came from a street read as a person ("Rhys y
  Bont", see the particle rule) whose initials the canary then found in lower case;
- a first name alone after a house number ("31 Rhys y Bont") is not a person.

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
    m.mask("Mr and Mrs ap Gwynfor\nRhosyn Cottage\n31 Rhys y Bont\nChester\n")
    t = ("If the courier is late, ring the depot desk (01632 960418) and, once through, ask for the yard. "
         "Gates open at 8 a.m. on weekdays.")
    assert not [s for s in m.scan(t) if s.kind == "PERSON"]
    assert "once through, ask" in m.mask(t).text


def test_first_name_after_a_house_number_is_not_a_person():
    m = _masker()
    r = m.mask("Rhosyn Cottage\n31 Rhys y Bont\nChester\n")
    assert not [s for s in r.spans if s.kind == "PERSON"]


def test_french_canary_unchanged_for_initials():
    m = _masker("fr")
    m.mask("Maître Anatole Marchetti représente la société Quillfern SAS.")
    t = "Approuvé par A. M. le 3 mai 2026."
    assert [s for s in m.scan(t) if s.kind == "PERSON"]


def test_post_town_line_under_a_numbered_street_is_not_a_person():
    m = _masker()
    text = "Unit 4\n18 Foundry Row\nChester\nCH1 9ZZ\n\nKind regards,\nHester Lund\n"
    r = m.mask(text)
    town = text.index("Chester")
    # Merge of 0.4.5: the address group now masks the whole address (Unit 4 to the postcode) as one ADDRESS.
    # The intent of this test stays: the post town is never a PERSON, it is either clear or inside the address.
    assert not [s for s in r.spans if s.kind == "PERSON" and s.start <= town < s.end]
    assert "\nChester\n" in r.text or [s for s in r.spans if s.kind == "ADDRESS" and s.start <= town < s.end]
