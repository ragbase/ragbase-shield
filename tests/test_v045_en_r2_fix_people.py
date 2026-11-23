"""v0.4.5 round 2 repair, English person rules (review "leaks", B1 and B2).

B1: the possessive "'s" after a Gaelic surname is never a part of the person span (the text after restore must be
the text before). B2: a division of a statute or of a pleading with a Roman numeral ("Count V. Conversion",
"Subchapter V.") is a heading, not "given name, middle initial, surname". Invented data only.
"""
from __future__ import annotations

import pytest

from ragbase_shield.engine import Masker, MemoryStore


def _mask(text: str, locale: str = "en"):
    m = Masker(MemoryStore(locale=locale), locale=locale, use_ner=False)
    res = m.mask(text)
    return m, res, [text[s.start:s.end] for s in res.spans if s.kind == "PERSON"]


@pytest.mark.parametrize("name", ["Ó Braonacháin", "Ní Mhaolchatha", "Nic Fhionnlaoich", "Mag Fhearghail",
                                  "Mac an tSionnaigh", "Ó hUallacháin"])
@pytest.mark.parametrize("apo", ["'", "’"])
def test_possessive_after_a_gaelic_surname_stays_outside(name, apo):
    text = f"We act for Mr {name}. Mr {name}{apo}s car must be valued.\n"
    m, res, persons = _mask(text)
    assert name not in res.text
    assert not any(p.endswith(("'s", "’s", "'", "’")) for p in persons), persons
    assert f"{apo}s car" in res.text
    assert m.unmask(res.text) == text


def test_possessive_gaelic_one_person_one_code():
    text = "Mr Caoimhín Ó Braonacháin died. Caoimhín Ó Braonacháin's will is lost.\n"
    m, res, persons = _mask(text)
    codes = {w.strip(".,'’s") for w in res.text.split() if w.startswith("PERSON_")}
    assert len(codes) == 1, res.text
    assert m.unmask(res.text) == text


@pytest.mark.parametrize("line", [
    "Count V. Conversion", "Count V. Trespass", "Count V. Negligence", "COUNT V. CONVERSION",
    "Amendment V. Takings", "Book V. Obligations", "Canon V. Diligence", "Directive V. Scope",
    "Subsection V. Definitions apply.", "Subtitle V. Miscellaneous provisions apply.",
    "Title V. Enforcement", "Count X. Nuisance", "Count I. Fraud", "Subpart C. Remedies",
    "Protocol I. Property", "Recital D. Background",
    "Plaintiff realleges Count V. Conversion of the goods took place in May.",
    "The Debtor filed under Subchapter V. Timekeepers billed 14 hours.",
])
def test_heading_with_a_roman_numeral_is_no_person(line):
    m, res, persons = _mask(line + "\n")
    assert persons == [], persons
    assert res.text == line + "\n"


def test_given_name_middle_initial_surname_is_still_a_person():
    _, res, persons = _mask("We met Chukwunonso V. Tarrant last week. Ottilie M. Brackenthwaite signed.\n")
    assert "Chukwunonso V. Tarrant" in persons and "Ottilie M. Brackenthwaite" in persons
    _, res, persons = _mask("The buyer is Victor V. Hartsell of Leeds.\n")
    assert "Victor V. Hartsell" in persons


def test_french_text_is_not_touched_by_these_rules():
    text = "Voir le Titre V. Dispositions finales. Le Livre V. Obligations s'applique.\n"
    _, res, persons = _mask(text, "fr")
    assert res.text == text
