"""v0.4.5 (robust group): English dates of birth.

Rules (general properties of English forms and records, no value of any test set):
- Month names: September, October and November written in full are months in the day-month-year order
  ("2 September 1975"); the English rule uses the English month table, the shared French tables do not move.
- An English birth label ("date of birth", "birth date", "year of birth", "DOB", "D.O.B.", "born", "born on",
  "born in") may be followed by "(", "[", "-", a dash, "is" or "was" before the date.
- A month and year, or a year alone, is a birth date ONLY after a strong label ("date of birth", "birth date",
  "year of birth", DOB, or "born" right after "(" or ", "); after a bare "born in" it stays readable.
- English only: the detector carries ``langs = ("en",)``; a French text never runs it.

Every name and date below is invented.
"""
from __future__ import annotations

import pytest

from ragbase_shield.engine import Masker, MemoryStore
from ragbase_shield.engine import detectors as det


def mask(text: str, lang: str = "en") -> str:
    return Masker(MemoryStore(locale=lang), locale=lang, use_ner=False, language=lang).mask(text).text


@pytest.mark.parametrize("text, date", [
    ("The witness Mr Quillon Ardway was born on 2 September 1975 near the coast.", "2 September 1975"),
    ("Date of birth: 14 November 1979. The claimant lives in a rented flat.", "14 November 1979"),
    ("She was born 9 October 1983 and moved to the city as a child.", "9 October 1983"),
    ("The applicant gave her DOB (March 3, 1979) when she signed the agreement.", "March 3, 1979"),
    ("His D.O.B. is 7 October 1968 and he has worked there for twenty years.", "7 October 1968"),
    ("Birth date - 30 June 1990. The tenant pays the rent monthly.", "30 June 1990"),
    ("DOB [12/04/1971] appears on the identity form of the respondent.", "12/04/1971"),
    ("Date of Birth: 1981. The respondent was employed as an operative.", "1981"),
    ("Year of birth: 1962 (as stated on the form filed by the applicant).", "1962"),
    ("The witness, born in 1983, came here as a child with her parents.", "1983"),
    ("DOB: May 1990, according to the copy of the passport on the file.", "May 1990"),
    ("He was born on the 2nd of November 1958 in a village by the sea.", "2nd of November 1958"),
])
def test_english_birth_dates_are_masked(text, date):
    out = mask(text)
    assert date not in out
    assert "BIRTHDATE_1" in out


@pytest.mark.parametrize("text", [
    "In 1984 the company was founded, and in 2001 it moved to new offices.",
    "The Employment Rights Act 1996 applies, and the hearing is listed for 4 November 2026.",
    "The lease was signed on 3 September 2024 and ends on 2 September 2027.",
    "The claim was issued in October 2025 and served in November 2025.",
    "Section 98 of the 1996 Act was considered by the tribunal in 2019.",
    "The idea was born in the meeting of the board held in 2021.",
    "The new policy, born out of the 2008 crisis, applies from 1 October 2026.",
])
def test_ordinary_english_dates_and_years_stay(text):
    assert mask(text) == text


def test_month_tables_know_september_october_november():
    for month in ("September", "October", "November"):
        m = det._EN_DOB_RE.search(f"born on 21 {month} 1977")
        assert m is not None and m.group("d2") == f"21 {month} 1977"


def test_the_english_detector_does_not_run_on_french_text():
    text = "DOB (12 mars 1971). Date of birth: 1975. Le contrat du 3 septembre 2024 est signé."
    fr = [c for c in det.detect_candidates(text, lang="fr") if c.detector == "birthdate_en"]
    en = [c for c in det.detect_candidates(text, lang="en") if c.detector == "birthdate_en"]
    assert fr == []
    assert [text[c.start:c.end] for c in en] == ["1975"]


@pytest.mark.parametrize("text", [
    "Le bail a été signé le 3 septembre 2024 à Rennes et prend fin le 2 septembre 2027.",
    "La société a été créée en 1984 et a déménagé en 2001 dans de nouveaux locaux.",
    "Le contrat de travail a pris effet le 1er octobre 2019 pour une durée indéterminée.",
])
def test_french_ordinary_dates_unchanged(text):
    assert mask(text, "fr") == text


def test_french_birth_date_still_masked_as_before():
    out = mask("Madame Odile Brasquelin, née le 12 mars 1971 à Angers, demeurant à Rennes.", "fr")
    assert "12 mars 1971" not in out
