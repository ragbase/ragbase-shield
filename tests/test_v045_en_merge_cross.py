"""v0.4.5 merge: points where two English groups meet (legal, refs, addr, ids, people).

a. A legal reference wins over an address: a neutral citation or a court name after a number or a year is never
   read as a street ("[2014] UKSC 13 the Supreme Court", "Index No. <n>/<year>, Supreme Court of ...").
b. The city and state of a US address are inside the address span ("..., New York, New York 10018").
c. One kind for one thing: the value after a client or matter label ("Client no.", "Client ID", "Matter no.") is a
   firm reference (CASE_REF), masked whole, with one code; an account label keeps ACCOUNT_NUMBER.
d. A known surname inside a published case name before a law report citation stays readable.

Invented data only.
"""
from __future__ import annotations

import pytest

from ragbase_shield.engine import Masker, MemoryStore


def _masker(lang: str = "en") -> Masker:
    return Masker(MemoryStore(locale=lang), locale=lang, use_ner=False)


def _spans(text: str):
    r = _masker().mask(text)
    return r, [(s.kind, text[s.start:s.end]) for s in r.spans]


# --- a. a legal reference wins over an address -------------------------------------------------------------------

@pytest.mark.parametrize("text, court", [
    ("Following [2014] UKSC 13 the Supreme Court said more.", "the Supreme Court"),
    ("See [2019] EWCA Civ 1234, Court of Appeal, at para 12.", "Court of Appeal"),
    ("In [2021] UKSC 5 the Supreme Court of the United Kingdom agreed.", "the Supreme Court"),
])
def test_a_neutral_citation_number_is_not_a_house_number(text, court):
    r, spans = _spans(text)
    assert spans == []
    assert court in r.text


@pytest.mark.parametrize("text, value", [
    ("See Index No. 604417/2027, Supreme Court of the State of New York, County of Kings.", "604417/2027"),
    ("Index No. 604417/2027, Supreme Court", "604417/2027"),
    ("Index No. 604417/2027 was filed in the Supreme Court of the State of New York.", "604417/2027"),
])
def test_a_index_number_whole_and_court_kept(text, value):
    r, spans = _spans(text)
    assert spans == [("CASE_REF", value)]
    assert "Supreme Court" in r.text


def test_a_real_address_with_court_street_is_still_masked():
    text = "Serve the papers at 14 Court Street, Brooklyn, NY 11201 before noon."
    _, spans = _spans(text)
    assert spans == [("ADDRESS", "14 Court Street, Brooklyn, NY 11201")]


def test_a_year_then_court_in_prose_is_not_an_address():
    text = "Filed 3 March 2027, Supreme Court of the State of New York."
    _, spans = _spans(text)
    assert not [k for k, _ in spans if k == "ADDRESS"]


# --- b. US city and state inside the address --------------------------------------------------------------------

@pytest.mark.parametrize("text, addr", [
    ("The tenant lives at 410 Ninth Avenue, New York, New York 10001 and pays monthly.",
     "410 Ninth Avenue, New York, New York 10001"),
    ("Send it to 77 Larkspur Road, Springfield, Illinois 62704 by Friday.",
     "77 Larkspur Road, Springfield, Illinois 62704"),
    ("Office: 1200 Elm Street, Suite 400, Dallas, TX 75201.", "1200 Elm Street, Suite 400, Dallas, TX 75201"),
])
def test_b_city_and_state_inside_us_address(text, addr):
    _, spans = _spans(text)
    assert ("ADDRESS", addr) in spans
    assert len([k for k, _ in spans if k == "ADDRESS"]) == 1


# --- c. one kind for one thing ----------------------------------------------------------------------------------

@pytest.mark.parametrize("label", ["Client no.", "Client No:", "Client ID", "Client ID:", "Client #", "Client number",
                                   "Matter no.", "Matter No:", "Matter ID", "Matter ID:", "Client ref:"])
@pytest.mark.parametrize("value", ["558213", "KT-40917", "6604/012", "88120.0031", "MX/LIT/5521"])
def test_c_client_and_matter_labels_give_one_case_ref(label, value):
    text = "The " + label + " " + value + " is noted."
    r, spans = _spans(text)
    assert spans == [("CASE_REF", value)], spans
    assert len(r.codes) == 1


@pytest.mark.parametrize("label", ["Account no.", "Acc. no.", "Client account no.", "Customer no."])
def test_c_account_labels_keep_account_number(label):
    text = "The " + label + " 30449812 is noted."
    _, spans = _spans(text)
    assert spans == [("ACCOUNT_NUMBER", "30449812")], spans


def test_c_same_value_twice_gets_one_code():
    text = "Client no. 558213\nPlease quote Client ID 558213 on every invoice."
    r, spans = _spans(text)
    assert [k for k, _ in spans] == ["CASE_REF", "CASE_REF"]
    assert len(set(r.codes)) == 1


# --- d. a surname inside a published case name stays readable -----------------------------------------------------

@pytest.mark.parametrize("text, kept", [
    ("As held in Morgan v Underhill [2001] 1 AC 596, the rule applies.", "Morgan v Underhill"),
    ("See Re Patel's Settlement [1990] Ch 210 for the test.", "Re Patel's Settlement"),
    ("In Hughes v Barrow [2015] UKSC 11 the court agreed.", "Hughes v Barrow"),
    ("Evans v. Carter, 410 U.S. 113 (1973), is cited.", "Evans v. Carter"),
])
def test_d_surname_in_cited_case_name_stays_readable(text, kept):
    r, spans = _spans(text)
    assert kept in r.text, (r.text, spans)
