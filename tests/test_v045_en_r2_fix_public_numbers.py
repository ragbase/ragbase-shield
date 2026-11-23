"""v0.4.5 round 2 repair (review "general_speed_diff", B4 and B5): public numbers of standards and securities.

B4: only the true shape of a standard designation stays readable (ISO and IEC: 1 to 5 digits, parts of 1 or 2
digits, a year; ASTM: one letter and 1 to 4 digits; IEEE: digits with dots; NFPA: 1 to 4 digits), and never after
the label of a private number (customer, membership, loan, account). B5: an ISIN is masked after every cue form, as
in 0.4.4 (no decision exists to open it). Invented data only.
"""
from __future__ import annotations

import pytest

from ragbase_shield.engine import Masker, MemoryStore


def _mask(text: str, locale: str = "en") -> str:
    return Masker(MemoryStore(locale=locale), locale=locale, use_ner=False).mask(text).text


@pytest.mark.parametrize("text, value", [
    ("Customer number ISO 5328917 is on the bill.\n", "5328917"),
    ("Membership no. ASTM 88231156 expired.\n", "88231156"),
    ("Loan no. NFPA 8155231 was repaid.\n", "8155231"),
    ("Policy number: IEC 71475-5582 renews in June.\n", "71475-5582"),
    ("Account no. ANSI 6612087 is closed.\n", "6612087"),
    ("Customer number ISO 9001 is on the bill.\n", "9001"),
])
def test_private_number_that_starts_like_a_standard_is_masked(text, value):
    assert value not in _mask(text)


@pytest.mark.parametrize("text", [
    "The wiring meets IEC 60364-4-41 and ISO 9001:2015.\n",
    "The firm holds ISO/IEC 27001:2022. See ASTM D4169 and IEEE 802.11 and NFPA 70.\n",
    "The Supplier shall comply with BS EN ISO 14001 and ANSI Z87.1.\n",
    "Policy ISO 27001 applies to all staff.\n",
])
def test_standard_designations_stay_readable(text):
    assert _mask(text) == text


@pytest.mark.parametrize("text, value", [
    ("The bond has ISIN GB0007421356\n", "GB0007421356"),
    ("ISIN no. FR0010451203 is held.\n", "FR0010451203"),
    ("ISIN: US4581401001.\n", "US4581401001"),
])
def test_isin_is_masked_after_every_cue_form(text, value):
    assert value not in _mask(text)


def test_cusip_is_not_read_as_a_french_company_number():
    out = _mask("CUSIP 458140100 is the security.\n")
    assert "SIREN" not in out
