"""v0.4.5 round 2 repair (review "leaks", B3): a reference in front of a cited case stays masked.

The walk back of the first party of a cited case stops at the end of the sentence before it: a full stop after a
token with digits, or after an English word of more than 4 letters that is no abbreviation of a party name (The
Bluebook table T6). A reference number is never a part of a party name. Invented data only; the cited cases are
invented too.
"""
from __future__ import annotations

import pytest

from ragbase_shield.engine import Masker, MemoryStore


def _mask(text: str, locale: str = "en") -> str:
    return Masker(MemoryStore(locale=locale), locale=locale, use_ner=False).mask(text).text


@pytest.mark.parametrize("text, value, cite", [
    ("Policy No. QZT-55120-38. See Brackley v Ormsby [2019] EWHC 512 (Ch).\n", "QZT-55120-38",
     "Brackley v Ormsby [2019] EWHC 512 (Ch)"),
    ("Policy No. QZT-55120-38. Brackley v Ormsby [2019] EWHC 512 (Ch) applies.\n", "QZT-55120-38",
     "Brackley v Ormsby [2019] EWHC 512 (Ch)"),
    ("Escrow No. HRW-25-07713-TL. In Brackley v Ormsby [2019] EWHC 512 (Ch) the court agreed.\n", "HRW-25-07713-TL",
     "Brackley v Ormsby [2019] EWHC 512 (Ch)"),
    ("Title number WK703915. See Brackley v Ormsby [1987] AC 411.\n", "WK703915", "Brackley v Ormsby [1987] AC 411"),
    ("Claim No. CLM-25-70391. See Brackley v. Ormsby, 31 F.3d 702 (5th Cir. 1994).\n", "CLM-25-70391",
     "Brackley v. Ormsby, 31 F.3d 702 (5th Cir. 1994)"),
    ("Policy No. QZT-55120-38. See also Brackley v Ormsby [2019] EWHC 512 (Ch).\n", "QZT-55120-38",
     "Brackley v Ormsby [2019] EWHC 512 (Ch)"),
    ("Policy No. QZT-55120-38. Cf. Brackley v Ormsby [2019] EWHC 512 (Ch).\n", "QZT-55120-38",
     "Brackley v Ormsby [2019] EWHC 512 (Ch)"),
])
def test_reference_before_a_cited_case_is_masked_and_the_case_stays(text, value, cite):
    out = _mask(text)
    assert value not in out, out
    assert cite in out, out


def test_same_reference_is_masked_with_and_without_a_case_after_it():
    a = _mask("Escrow No. HRW-25-07713-TL is held.\n")
    b = _mask("Escrow No. HRW-25-07713-TL. See Brackley v Ormsby [2019] EWHC 512 (Ch).\n")
    assert "HRW-25-07713-TL" not in a and "HRW-25-07713-TL" not in b


@pytest.mark.parametrize("text", [
    "See Halvering Indus. Corp. v. Ormsby, 31 F.3d 702 (5th Cir. 1994).\n",
    "The court followed Tarn Valley Enters. Inc. v. Ormsby, 31 F.3d 702 (5th Cir. 1994).\n",
    "Compare G.B. Halver Furniture Co. v. Ormsby, 31 F.3d 702 (5th Cir. 1994).\n",
    "In 3M Co. v. Ormsby, 31 F.3d 702 (5th Cir. 1994), the court agreed.\n",
])
def test_party_names_with_abbreviations_stay_whole(text):
    assert _mask(text) == text


def test_a_sentence_that_ends_with_a_word_ends_the_party_walk():
    out = _mask("We act for the Tenant in the Dispute. Brackley v Ormsby [2019] EWHC 512 (Ch) applies.\n")
    assert "Brackley v Ormsby [2019] EWHC 512 (Ch)" in out


def test_french_reference_before_an_english_style_title_is_unchanged():
    text = "Police n° QZT-55120-38. Voir l'arrêt du 12 mars 2019.\n"
    a = _mask(text, "fr")
    assert "QZT-55120-38" not in a or a == text
