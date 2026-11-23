"""0.4.5, close-out of round 2 (persons and organisations), point N10: Gaelic particles in firm names.

- An Irish surname particle (Ó, Ní, Nic, Uí, Ua, Mac, Mag, Mc) right before a company name found by the rules is the
  first word of that name ("Ó Murchú Breathnach Solicitors"): it was left readable before the company code.
- A Gaelic surname found by the people rules and followed by a second surname that is no English word, no given
  name and no place ("Ó Ceallaigh Ruane, solicitors": a firm of two surnames) takes that word into the same span:
  the second surname was left readable.

All texts are invented."""
from __future__ import annotations

import pytest

from ragbase_shield.engine import Masker, MemoryStore


def _mask(text: str, locale: str = "en") -> str:
    return Masker(MemoryStore(locale=locale), locale=locale, use_ner=False).mask(text).text


@pytest.mark.parametrize("text, gone", [
    ("We wrote to Ó Murchú Breathnach Solicitors on Monday.", ("Ó", "Murchú", "Breathnach")),
    ("Brennan & Ó Laoire Funeral Directors arranged it.", ("Ó", "Laoire")),
    ("The firm of Ó Briain Ruttle & Co acts for the seller.", ("Ó", "Briain", "Ruttle")),
    ("The claim of Ó Duibhir Quarry Products Ltd failed.", ("Ó", "Duibhir")),
    ("Instructions from Ó Ceallaigh Ruane, solicitors.", ("Ó", "Ceallaigh", "Ruane")),
    ("Our agent is Nic Giolla Easpaig Ruttledge, auctioneers, of Sligo.", ("Easpaig", "Ruttledge")),
])
def test_gaelic_firm_names_are_masked_whole(text, gone):
    out = _mask(text)
    for w in gone:
        assert w not in out.split() and w + "," not in out.split(), out


@pytest.mark.parametrize("text, expected", [
    ("Seán Ó Ceallaigh is the tenant.", "PERSON_A is the tenant."),
    ("Mr Ó Ceallaigh said yes.", "Mr PERSON_A said yes."),
    ("Ó Ceallaigh Farm is sold.", "PERSON_A Farm is sold."),
    ("Ó Ceallaigh Solicitors replied.", None),
])
def test_gaelic_person_names_keep_their_span(text, expected):
    out = _mask(text)
    if expected is not None:
        assert out == expected
    else:
        assert "Ó" not in out.split() and "Ceallaigh" not in out and "replied" in out, out


@pytest.mark.parametrize("text", [
    "Maître Ó Ceallaigh Ruane a écrit au juge.",
    "Le cabinet Ó Murchú Breathnach Solicitors a répondu.",
])
def test_french_is_unchanged(text):
    assert _mask(text, "fr") == text
