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
