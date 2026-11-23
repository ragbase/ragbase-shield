"""v0.4.5 round 2 repair (reviews "leaks" S5, "general_speed_diff" S6): two address forms of public standards.

A British Forces Post Office number is an address (Royal Mail PAF). A private mailbox "PMB" is a unit inside a US
delivery line (USPS DMM 508.1.9), so the address is one value. Invented data only.
"""
from __future__ import annotations

import pytest

from ragbase_shield.engine import Masker, MemoryStore


def _spans(text: str, locale: str = "en"):
    res = Masker(MemoryStore(locale=locale), locale=locale, use_ner=False).mask(text)
    return res.text, [text[s.start:s.end] for s in res.spans if s.kind == "ADDRESS"]


@pytest.mark.parametrize("text, value", [
    ("Write to him at BFPO 613.\n", "BFPO 613"),
    ("Cpl Hartsell, 2 Bn, BFPO 58\n", "BFPO 58"),
])
def test_bfpo_number_is_an_address(text, value):
    out, spans = _spans(text)
    assert value not in out and any(value in s for s in spans), (out, spans)


def test_private_mailbox_is_inside_the_us_address():
    text = "She lives at 6613 W Larkspur Ave PMB 305, Mesa, AZ 85201.\n"
    out, spans = _spans(text)
    assert "PMB" not in out and "305" not in out, out
    assert len(spans) == 1, spans


def test_other_text_with_these_letters_is_unchanged():
    for text in ("The BFPO system is run by the MOD.\n", "The PMB project was closed in 2026.\n"):
        assert _spans(text)[0] == text


def test_french_text_is_unchanged():
    text = "Le courrier part pour le secteur BFPO sans numéro.\n"
    assert _spans(text, "fr")[0] == text
