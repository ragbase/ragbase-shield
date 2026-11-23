"""0.4.5 round 2 close-out (numbers, references, addresses), point M4: public numbers are no personal data.

A number right after the name of a public numbering series of securities or publications (CUSIP, ISIN, SEDOL,
FIGI, ISBN, ISSN) names a security or a book: a CUSIP of 9 digits was coded as a French company number (SIREN). The
designation of a standard (ISO, IEC, ANSI, ASTM, IEEE, NFPA, "BS EN ISO") after "Policy" or "Plan" was coded as an
account number, sometimes in part ("ACCOUNT_1:2015"). Both stay readable in English text; a private number after
the same labels is still masked, and French text keeps the 0.4.4 result. Invented text; the security numbers are
check-digit valid test values.
"""
from __future__ import annotations

import pytest

from ragbase_shield.engine import Masker, MemoryStore


def _mask(text: str, lang: str = "en") -> str:
    return Masker(MemoryStore(locale=lang), locale=lang, use_ner=False).mask(text).text


@pytest.mark.parametrize("text", [
    "The Notes (CUSIP No. 037833100) mature in 2031.",
    "CUSIP Number: 037833100 is quoted.",
    "The bonds carry CUSIP 912828YK0 and SEDOL B03MLX2.",
    "The book (ISBN 978-0-19-954879-1) and the journal ISSN 2049-3630 are cited.",
    "Policy ISO-9001 is in force. Policy ISO 9001:2015 was audited.",
    "Plan ISO 14001 and account ISO/IEC 27001 are named in the tender.",
    "Policy No. BS EN ISO 9001 applies; policy ASTM D4169 too.",
    "The works follow IEEE 802.11 and NFPA 70 under policy ANSI/ASTM E119.",
])
def test_public_numbers_stay_readable(text):
    assert _mask(text) == text


def test_one_value_is_readable_everywhere_once_a_series_cue_names_it():
    text = "The code 912828YK0 appears alone. The fund holds CUSIP 912828YK0."
    assert _mask(text) == text


def test_isin_is_masked_as_in_0_4_4():
    # repair of round 2 (general B5): no decision opens the ISIN, so it stays masked after every cue form
    out = _mask("The code US0378331005 appears alone. The fund holds ISIN US0378331005. ISIN No. GB00B03MLX29.")
    assert "US0378331005" not in out and "GB00B03MLX29" not in out


@pytest.mark.parametrize("text, secret", [
    ("Policy No. PLC-4471-0098 is in force.", "PLC-4471-0098"),
    ("Policy EN-44012 and account BS 761234 are ours.", "44012"),
    ("Account number 037833100 at the bank.", "037833100"),
    ("The supplier quoted ISO 9001 and account 77120045.", "77120045"),
    ("Employee ID IEEE-44817 was issued.", "44817"),
    ("The private code US0378331005 was sent.", "US0378331005"),
])
def test_private_numbers_are_still_masked(text, secret):
    assert secret not in _mask(text)


def test_french_text_keeps_the_0_4_4_result():
    out = _mask("La société détient le code ISIN FR0000120271 et le SIREN 552 100 554.", "fr")
    assert "FR0000120271" not in out and "552 100 554" not in out
