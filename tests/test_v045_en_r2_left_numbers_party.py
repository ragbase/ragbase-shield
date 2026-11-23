"""0.4.5 round 2 close-out (numbers, references, addresses), point M6: a person before the body of party X.

A case name gives a person by the surname and a body by its full name (The Bluebook rule 10.2.1(g), OSCOLA 2.1.1).
It never holds "<given name> <surname> of <body>". When the text writes that form before " v " and a citation,
the person is a person of the text, not a part of the protected case name, and is masked as in 0.4.4; the citation
itself stays readable. Bodies with "of" ("Mayor of X", "Bank of X", "Governors of X School") keep their start.
Invented names.
"""
from __future__ import annotations

import pytest

from ragbase_shield.engine import Masker, MemoryStore


def _mask(text: str, lang: str = "en") -> str:
    return Masker(MemoryStore(locale=lang), locale=lang, use_ner=False).mask(text).text


@pytest.mark.parametrize("text, name, cite", [
    ("Orla Fenwicke of Marrowby LLP v Castellan [2020] EWHC 91 (QB) at [14].", "Fenwicke", "v Castellan [2020] EWHC 91 (QB)"),
    ("The statement of Cormac Hartigane of Halbrooke Ltd v Dunmorrow Ltd [2019] EWHC 221 (Ch) is at tab 4.",
     "Hartigane", "v Dunmorrow Ltd [2019] EWHC 221 (Ch)"),
    ("Per Fiona Kesslar of Brantwode Estates Ltd v Pellett [2011] UKSC 4, the test is strict.", "Kesslar",
     "v Pellett [2011] UKSC 4"),
])
def test_person_before_the_body_is_masked_and_the_citation_stays(text, name, cite):
    out = _mask(text)
    assert name not in out and cite in out, out


@pytest.mark.parametrize("text", [
    "Mayor of Kessock v Dunmorrow [2019] EWCA Civ 221 was followed.",
    "Governors of Halbrooke School v Pellett [2001] 1 WLR 5 is the authority.",
    "Bank of Avalon v Dunmorrow [2019] EWCA Civ 221 applies.",
    "Chief Constable of Kessock Police v Dunmorrow [2019] EWCA Civ 221 applies.",
    "Fenwicke v Castellan [2020] EWHC 91 (QB) at [14] was cited.",
])
def test_case_names_with_of_stay_readable(text):
    assert _mask(text) == text
