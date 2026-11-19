"""v0.4.5 (robust group): tests added after the hostile review (defects D1 to D8).

- D1: the English birth-date rule must stay linear on long runs of spaces or tabs after a label.
- D2: "L.C." after a judge (Lord Chancellor) is not a company form; "Lord" stays readable.
- D3: a year alone after a bare "born" or "born in" in a rule of law or in ordinary text stays readable.
- D4: "Chambers" is a common surname; it is not a company suffix.
- D5: a French text with an English month name gives the same output as 0.4.4.
- D6: "a Delaware L.L.C." names the state of the company, not a company.
- D8: more English birth-date forms (plural label, lower-case "dob:", "b.", place before the date, format hint,
  "the 3rd day of", "given as").

Every name, place and date below is invented.
"""
from __future__ import annotations

import time

import pytest

from ragbase_shield.engine import Masker, MemoryStore


def mask(text: str, lang: str = "en") -> str:
    return Masker(MemoryStore(locale=lang), locale=lang, use_ner=False, language=lang).mask(text).text


# D1 ------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("text", [
    "DOB" + "\t" * 50000 + "x",
    "born" + " " * 50000 + "x",
    "Date of birth" + " " * 50000 + "x",
    "Name\tDOB" + "\t" * 50000 + "x",
])
def test_birth_label_before_long_whitespace_is_fast(text):
    from ragbase_shield.engine import detectors as det
    t0 = time.perf_counter()
    list(det._find_birthdate_en(text))
    assert time.perf_counter() - t0 < 0.5  # the rule alone: about 0.02 s (quadratic before the fix: hours)
    t0 = time.perf_counter()
    mask(text)
    assert time.perf_counter() - t0 < 3.0  # the whole engine: about 0.3 s, as 0.4.4; loose for a busy machine


# D2 ------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("text", [
    "Lord Hailsham L.C. said that the rule was clear.",
    "The Lord Chancellor, Lord Irvine of Lairg L.C., laid the order before Parliament.",
    "Lord Denning M.R. and Lord Hailsham L.C. disagreed on the point.",
])
def test_lord_chancellor_initials_are_not_a_company(text):
    out = mask(text)
    assert "COMPANY" not in out, out
    assert "Lord" in out
    if "Lord Chancellor" in text:
        assert "The Lord Chancellor" in out, out


def test_lc_is_not_a_listed_form():
    from ragbase_shield.engine import locale as lc
    assert lc.legal_form("L.C.", lc.bundle("en")) is None


# D3 ------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("text", [
    "Women born in 1953 reach state pension age under the Pensions Act 2011.",
    "Employees born in 1970 or earlier may retire at 60.",
    "Children born in 2010 or later are covered by the new scheme.",
    "Any child born in 2005 must attend school until 18.",
    "The partnership was born in 2015 when the two firms merged.",
    "The movement was born in 1968 in a small town.",
    "First born: 2019. Second born: 2021.",
    "The scheme was born in March 2004 out of a review of the old rules.",
])
def test_year_after_bare_born_stays(text):
    assert "BIRTHDATE" not in mask(text)


@pytest.mark.parametrize("text, date", [
    ("Mr Hallam Quorrel (born 1977) is the second respondent.", "1977"),
    ("The tenant, Ms Brinna Toller, born 1981, signed the lease.", "1981"),
    ("Ms Ardith Venmore (born in May 1986) gave evidence.", "May 1986"),
    ("She was born on 2 September 1975 in a small village.", "2 September 1975"),
])
def test_born_with_a_strong_context_is_masked(text, date):
    out = mask(text)
    assert date not in out and "BIRTHDATE_1" in out, out


# D4 ------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("text", [
    "Mr Chambers said the payment was late.",
    "Dr Margaret Chambers examined the claimant in May.",
    "John Chambers and Sarah Chambers are the joint tenants.",
])
def test_chambers_as_a_surname_is_a_person(text):
    out = mask(text)
    assert "Chambers" not in out, out
    assert "COMPANY" not in out, out
    assert "PERSON_A" in out


@pytest.mark.parametrize("text", [
    "The Senate Chambers were closed for repairs.",
    "The Commons Chambers and the Lords Chambers sit in the same building.",
])
def test_chambers_of_a_house_stay(text):
    assert mask(text) == text


# D5 ------------------------------------------------------------------------------------------------------------

def test_french_text_with_an_english_month_is_unchanged():
    text = "Monsieur Gaspard Lemoullec, né le 2 September 1975 à Londres, demeure à Rennes."
    out = mask(text, "fr")
    assert "2 September 1975" in out and "Londres" in out, out


# D6 ------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("text", [
    "The buyer is a Delaware L.L.C. with its office in New York.",
    "The seller is a Texas P.A. owned by two doctors.",
    "The guarantor is a Delaware LLC formed last year.",
    "See Smith v. Jones, P.A., 45 So. 3d 789 (Fla. 2010).",
])
def test_state_before_a_form_is_not_a_company(text):
    assert "COMPANY" not in mask(text)


# D8 ------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("text, dates", [
    ("Dates of birth: 03/10/1977 and 11/09/1980. Both live at the same address.", ["03/10/1977", "11/09/1980"]),
    ("dob: 1979-02-28 (copy of the passport on the file).", ["1979-02-28"]),
    ("Mr Corwen Ashdale (b. 3 October 1977) is the director.", ["3 October 1977"]),
    ("Ms Pell Varrick, b. 1977, is the second claimant.", ["1977"]),
    ("Date and place of birth: Kilbrena, 3 October 1977.", ["3 October 1977"]),
    ("Date of birth (DD/MM/YYYY): 17/09/1974. Nationality: Irish.", ["17/09/1974"]),
    ("He was born on the 3rd day of October 1977 in a small town.", ["3rd day of October 1977"]),
    ("His D.O.B. was given as 10/03/1977 on the form.", ["10/03/1977"]),
    ("DOB: c. 1984. The witness could not give the exact day.", ["1984"]),
    ("Date of Birth:\n12 May 1966\nNationality: British", ["12 May 1966"]),
    ("Name:            Tamsin Oakridge\nYear of birth:                 1972\nCity: Leeds", ["1972"]),
])
def test_more_birth_date_forms(text, dates):
    out = mask(text)
    for d in dates:
        assert d not in out, out
    assert "BIRTHDATE_1" in out, out


@pytest.mark.parametrize("text", [
    "Date of birth of the scheme: see section 4. The rule came into force on 3 October 2017.",
    "The court considered sub-paragraphs (a), (b) and (c) in 2019.",
])
def test_ordinary_text_near_birth_words_stays(text):
    out = mask(text)
    assert "BIRTHDATE" not in out, out
