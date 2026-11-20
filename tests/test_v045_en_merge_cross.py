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


# --- e. two changes of the legal builder outside its scope ---------------------------------------------------------

@pytest.mark.parametrize("text, kept", [
    ("The parties signed the Master Hosting and Support Services Agreement.",
     "Master Hosting and Support Services Agreement"),
    ("The parties signed the General Terms and Conditions Agreement.", "General Terms and Conditions Agreement"),
])
def test_e_contract_title_after_a_title_word_stays_readable(text, kept):
    r, _ = _spans(text)
    assert kept in r.text


@pytest.mark.parametrize("text, name", [
    ("Please read the Major Pellow Statement before the hearing.", "Pellow"),
    ("Exhibit 4 is the Counsel Anna Ressick Letter of 3 May.", "Anna Ressick"),
    ("The General Thornbury Order was served.", "Thornbury"),
])
def test_e_a_person_after_a_title_word_is_masked_before_a_document_word(text, name):
    r, spans = _spans(text)
    assert name not in r.text, spans
    assert ("PERSON", name) in spans


@pytest.mark.parametrize("text, kept", [
    ("WITHOUT PREJUDICE SAVE AS TO COSTS\nDear Sirs,", "WITHOUT PREJUDICE SAVE AS TO COSTS"),
])
def test_e_two_letter_word_before_a_capital_preposition_is_not_a_form(text, kept):
    r, _ = _spans(text)
    assert kept in r.text


def test_e_two_letter_legal_form_before_a_capital_preposition_is_still_a_form():
    # "AG" is a legal form, not an English word: the company before it is still found (0.4.4 behaviour)
    text = "THE CLAIMANT SHALL TRANSFER THE SHARES TO VELMARK AG BY 4 PM."
    r, _ = _spans(text)
    assert "VELMARK" not in r.text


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


# --- f. other clashes found in the merge --------------------------------------------------------------------------

@pytest.mark.parametrize("text, kept", [
    # people: the broad first-name list holds surnames too ("Jones", "Ellison"); legal: the citation protection
    # must also cover a docket citation (The Bluebook 10.8.1) and a citation broken over two lines
    ("See Garrow v. Jones, No. 1:19-cv-01234 (S.D.N.Y. Jan. 2, 2020).", "Garrow v. Jones"),
    ("See Garrow v. Jones, No. 1:19-cv-01234, 2020 WL 123456 (S.D.N.Y. Jan. 2, 2020).", "Garrow v. Jones"),
    ("As held in Varden v. Ellison,\n288 F.3d 101 (2d Cir. 2002), the rule applies.", "Varden v. Ellison"),
])
def test_f_party_of_a_cited_decision_stays_readable(text, kept):
    r, spans = _spans(text)
    assert kept in r.text, (r.text, spans)


def test_f_a_docket_without_a_court_date_is_not_a_citation():
    # the title of the client's own matter: no court and date parenthetical, so no citation protection
    text = "Our client Kessler Jones is the defendant in Garrow v. Jones, No. 4471."
    r, _ = _spans(text)
    assert "Kessler Jones" not in r.text


def test_f_a_citation_signal_is_not_a_given_name():
    # people: a capital word before a known surname is a given name; a citation signal (The Bluebook rule 1.2)
    # is not, so the person keeps one code
    text = ("Plaintiff Maria Sokolova sues Brennick Tools, Inc. "
            "Compare Sokolova v. Brennick Tools, Inc., 99 F.4th 1 (3d Cir. 2024).")
    r, spans = _spans(text)
    assert "Compare" in r.text, (r.text, spans)
    assert len({c for c in r.codes if c.startswith("PERSON_")}) == 1, r.codes


# --- merge 2: more checks of points a, c and d ----------------------------------------------------------------------

@pytest.mark.parametrize("text, addr", [
    ("The claimant lives at Flat 3, 12 Court Road, Harrow HA1 2AB. See [2014] UKSC 13 for the test.",
     "Flat 3, 12 Court Road, Harrow HA1 2AB"),
    ("Served at 200 Supreme Court Drive, Albany, NY 12207 under Index No. 604417/2027, Supreme Court of the State of "
     "New York.", "200 Supreme Court Drive, Albany, NY 12207"),
    ("Registered office: 1 Chancery Lane, London WC2A 1LS. Cited: [2019] EWCA Civ 1234, Court of Appeal.",
     "1 Chancery Lane, London WC2A 1LS"),
    ("The property at 7 Appeal Court Mews, Bristol BS1 4QA was let in 2014.", "7 Appeal Court Mews, Bristol BS1 4QA"),
])
def test_a_real_address_next_to_a_citation_or_court_is_kept_whole(text, addr):
    r, spans = _spans(text)
    assert ("ADDRESS", addr) in spans, spans
    for court in ("Supreme Court of the State", "Court of Appeal", "UKSC 13"):
        if court in text:
            assert court in r.text


_C_LABELS = ["Client no.", "Client ID", "Client #", "Client ref:", "Matter no.", "Matter ID", "Matter number",
             "File no.", "File ref:", "Case No.", "Claim No.", "Index No.", "Docket No.", "Account no.", "Customer ID",
             "Member no.", "Policy no.", "Our ref:", "Your ref:", "Employee ID", "Staff no.", "Employee no.",
             "Registration no.", "Loan no.", "Policy ID", "Matter ref:", "Claim ref:"]
_C_VALUES = ["448812", "AB-77812", "2231/004", "77310.0042", "QX/LIT/7731", "07123456", "12-3456789"]


@pytest.mark.parametrize("label", _C_LABELS)
def test_c_no_label_gives_a_part_mask_or_two_codes(label):
    # every value is masked whole or left as it is, and never gets two spans or two codes (two detectors that
    # both claim a label must agree on one span)
    for value in _C_VALUES:
        text = "The " + label + " " + value + " is noted."
        r, spans = _spans(text)
        vs = text.index(value)
        ve = vs + len(value)
        touching = [s for s in r.spans if s.start < ve and s.end > vs]
        assert len(touching) <= 1, (label, value, spans)
        assert len(set(r.codes)) <= 1, (label, value, r.codes)
        for s in touching:
            assert s.start <= vs and s.end >= ve, (label, value, spans)


@pytest.mark.parametrize("text, kept", [
    ("Davies v Underwood [2001] 1 AC 596 was applied.", "Davies v Underwood"),
    ("The court followed Davies v Underwood [2001] 1 AC 596 and Smith v. Jones, 410 U.S. 113 (1973).",
     "Smith v. Jones"),
    ("Jones v Taylor [2019] EWHC 1234 (Ch) at [12].", "Jones v Taylor"),
])
def test_d_known_surnames_in_a_cited_case_name_stay_readable(text, kept):
    r, spans = _spans(text)
    assert kept in r.text, (r.text, spans)


def test_d_a_party_of_the_file_with_the_same_surname_keeps_one_code():
    # 0.4.5 round 2 (refs): a case citation is public law and stays whole (LABELS.md: a case citation is always
    # legal_ref); it cites a person by the surname alone, so the same surname in the file is no proof of the same
    # person. The person of the file keeps one code where the file names him.
    text = "Davies v Underwood [2001] 1 AC 596 was applied. Mr Gareth Davies, the claimant, disagreed."
    r, _ = _spans(text)
    assert "Davies v Underwood [2001] 1 AC 596" in r.text
    assert "Gareth" not in r.text and "Mr Gareth Davies" not in r.text
    assert len({c for c in r.codes if c.startswith("PERSON_")}) == 1


def test_f_lower_case_mention_needs_a_real_given_name():
    # people: a rule may take a capital word before a full name as one more given name ("Loop Christine Adeyemi",
    # "I'll Brannock"). In a large dossier that first word then matched every "loop" or "i'll" typed in lower case.
    # Only a name of the first-name lists is a lower-case mention.
    from ragbase_shield.engine import en_people as enp

    persons = enp.people([("Loop Christine Adeyemi", object(), True), ("I'll Brannock", object(), True),
                          ("Fergal Pellow", object(), True)])
    text = "hi fergal, cool i'll loop with rob then. can you loop in fergal?\n"
    got = enp.lowercase_mentions(text, persons, common_ok=lambda *a: True, is_common=lambda w: False)
    assert [text[s:e] for s, e, _p in got] == ["fergal", "fergal"]
