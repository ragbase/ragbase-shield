"""0.4.5 (group "ids"): English identifiers named by a label (``engine/detectors_en_ids.py``).

Every number, name, company and place here is invented. The formats follow the issuers: Companies House, the
Irish CRO, HMRC, HM Land Registry, DVLA, ISO 3779 / 49 CFR 565, Pay.UK, HM Passport Office, Irish PPS, IRS, the
Illinois ARDC, the SRA and New York notary registrations."""
from __future__ import annotations

import time

import pytest

from ragbase_shield.engine import Masker, MemoryStore
from ragbase_shield.engine import detectors as det
from ragbase_shield.engine import detectors_en_ids as en_ids

NEW = {"en_label_id", "vin", "uk_licence", "notary_ny"}


def found(text, lang="en"):
    return [(c.kind, text[c.start:c.end]) for c in det._select(c for c in det.detect_candidates(text, lang=lang) if c.valid)
            if c.detector in NEW]


def masked(text):
    m = Masker(MemoryStore(locale="en"), locale="en", language="en", use_ner=False)
    return m.mask(text).text


def test_registered_for_english_texts_only():
    assert en_ids.find_en_labelled_ids.langs == ("en",)
    assert en_ids.find_en_shaped_ids.langs == ("en",)
    assert all(f in det.DETECTORS for f in en_ids.DETECTORS_EN_IDS)


# ---------------------------------------------------------------------------
# a. company, LLP, CRO and VAT numbers
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("text, value", [
    ("Brindlecote Widgets Ltd (company number 07345612) supplies the parts.", "07345612"),
    ("Harrowgate Stone Limited, company no. SC401276, of Perth.", "SC401276"),
    ("Pellow & Dunn LLP (LLP no. OC312456) is authorised by the SRA.", "OC312456"),
    ("a partnership registered in England and Wales (no. OC377102).", "OC377102"),
    ("registered in England and Wales under company number 08812290.", "08812290"),
    ("Lisnaree Foods Ltd, registered in Northern Ireland with number NI612045.", "NI612045"),
    ("Registered number: 05519034", "05519034"),
    ("Carrowmore Feeds DAC (CRO no. 612390), Unit 3, Ballyfin.", "612390"),
    ("Companies House number 09912744 was struck off.", "09912744"),
])
def test_company_numbers(text, value):
    assert ("ID_CODE", value) in found(text)


@pytest.mark.parametrize("text, value", [
    ("Quillmere Partners | VAT reg. no. GB 123 4567 89", "GB 123 4567 89"),
    ("VAT number: GB123456789", "GB123456789"),
    ("VAT registration number 284 1937 52", "284 1937 52"),
])
def test_vat_numbers(text, value):
    assert ("VAT", value) in found(text)


def test_company_negatives():
    assert found("the company number of staff rose to 120 in 2019") == []
    assert found("under section 994 of the Companies Act 2006 the court may order relief") == []
    assert found("registered in England and Wales on 12 March 2019") == []
    assert found("VAT at 20% on £1,250.00, plus VAT of £250.") == []
    assert found("(no VAT) £7.00") == []


# ---------------------------------------------------------------------------
# b. HM Land Registry title numbers
# ---------------------------------------------------------------------------

def test_title_numbers():
    text = "The land is registered under title number DN223344 and the yard is in title (WK51234)."
    assert found(text) == [("ID_CODE", "DN223344"), ("ID_CODE", "WK51234")]
    assert ("ID_CODE", "AGL190245") in found("Office copy entries, title AGL190245 (no VAT)")


def test_title_negatives_keep_the_law_readable():
    text = ("Title 42 of the U.S. Code and Title VII apply; Title IX claims; the title of the Act; "
            "title to the land passed in 1998; Title 26 U.S.C. § 501(c)(3).")
    assert found(text) == []
    assert masked(text) == text


# ---------------------------------------------------------------------------
# c. vehicles
# ---------------------------------------------------------------------------

def test_vehicle_registrations_and_vins():
    text = "He parked the van, registration KM63 TZX, and the car (reg. B123 XYZ, VIN 1M8GDM9AXKP042788)."
    assert found(text) == [("ID_CODE", "KM63 TZX"), ("ID_CODE", "B123 XYZ"), ("ID_CODE", "1M8GDM9AXKP042788")]
    assert ("ID_CODE", "241-D-12345") in found("Irish registration 241-D-12345 was seen.")
    assert ("ID_CODE", "QRT4821") in found("a white pickup, Nevada plate QRT4821, at the gate")


def test_vin_check_digit_without_a_label():
    assert en_ids.vin_check_ok("1M8GDM9AXKP042788")  # the ISO 3779 worked example, check digit "X"
    assert not en_ids.vin_check_ok("1M8GDM9A1KP042788")
    assert found("Chassis stamped 1M8GDM9AXKP042788 on the frame.") == [("ID_CODE", "1M8GDM9AXKP042788")]
    assert found("Chassis stamped 1M8GDM9A1KP042788 on the frame.") == []


def test_vehicle_negatives():
    text = ("registration of the charge on 12 March 2024; Reg. EEC 1408/71; the registration fee of 40 pounds; "
            "see Plate 12A; plate glass; the vehicle was 2019 registered.")
    assert found(text) == []


# ---------------------------------------------------------------------------
# d. sort codes, NSC, short account labels
# ---------------------------------------------------------------------------

def test_sort_codes_and_accounts():
    text = "Please pay to sort code 40-11-62, acc. 31926819. Irish account: NSC 93 11 52, acc. no. 22418093."
    assert found(text) == [("ACCOUNT_NUMBER", "40-11-62"), ("ACCOUNT_NUMBER", "31926819"),
                           ("ACCOUNT_NUMBER", "93 11 52"), ("ACCOUNT_NUMBER", "22418093")]
    assert ("ACCOUNT_NUMBER", "20-45-77") in found("  Sort code:       20-45-77\n  Account no.:     55120934")


def test_sort_code_negatives():
    assert found("a hearing on 12-03-24 and the order of 01-02-2025") == []
    assert found("acc. to the schedule, 12 items") == []


# ---------------------------------------------------------------------------
# e. passports, driving licences, PPS, EIN, UTR
# ---------------------------------------------------------------------------

def test_personal_ids():
    text = ("I have seen your passport (no. 533401872) and your driving licence (no. MORGA753116SM9IJ). "
            "Her Irish PPS number is 6543210QA; Ohio driver's license no. RT581204; UTR 12345 67890.")
    assert found(text) == [("ID_CODE", "533401872"), ("ID_CODE", "MORGA753116SM9IJ"), ("ID_CODE", "6543210QA"),
                           ("ID_CODE", "RT581204"), ("ID_CODE", "12345 67890")]
    assert ("ID_CODE", "XK4417290") in found("his own Irish passport number is XK4417290, given on intake")
    assert ("ID_CODE", "H520-3318-9011") in found("Illinois driver's license no. H520-3318-9011.")


def test_uk_licence_shape_needs_a_real_date_without_a_label():
    assert en_ids.uk_licence_date_ok("753116")       # month 53 = March (woman), day 11
    assert not en_ids.uk_licence_date_ok("713516")   # month 13
    assert found("Ref MORGA753116SM9IJ held") == [("ID_CODE", "MORGA753116SM9IJ")]
    assert found("Ref MORGA713516SM9IJ held") == []


def test_ein_is_masked_whole():
    text = "Client tax ID:    07-1234567\nBilling partner:  Jane Roe"
    out = masked(text)
    assert "07-1234567" not in out and "07-" not in out
    assert "IDENT_" in out
    assert ("ID_CODE", "07-1234567") in found("EIN 07-1234567 on the W-9")


def test_personal_id_negatives():
    text = ("Bring two passport photographs. The driving licence was issued 12-03-2019. "
            "The PPS office closed. Passport control at 2026.")
    assert found(text) == []


# ---------------------------------------------------------------------------
# f. professional numbers
# ---------------------------------------------------------------------------

def test_professional_numbers():
    text = ("Counsel: Maeve Corrin (ARDC No. 6281904); Paul Venn (State Bar of Nevada No. 012345); "
            "SRA ID 612345; Bar No. 24018837; SRA number 554102.")
    assert found(text) == [("ID_CODE", "6281904"), ("ID_CODE", "012345"), ("ID_CODE", "612345"),
                           ("ID_CODE", "24018837"), ("ID_CODE", "554102")]
    notary = "Sworn before me\nNOTARY PUBLIC, State of New York\nOrla Bennings\nNo. 02BE6612093\nQualified in Erie County"
    assert found(notary) == [("ID_CODE", "02BE6612093")]
    assert ("ID_CODE", "778812") in found("Notary commission no. 778812 expires soon")


def test_professional_negatives():
    text = ("He was barred for 2 years; the Bar Council; Bar Standards Board; Rule 1.5 of the SRA Code; "
            "a notary public in 2024; Bar No. 2019")
    assert found(text) == []
    assert found("Sworn before me, Orla Bennings, No. 02BE6612093") == []  # the shape alone, no notary word


# ---------------------------------------------------------------------------
# g. logins and card fragments
# ---------------------------------------------------------------------------

def test_logins():
    text = "Her login is tquillon. (login rbanerjee) Login: jdoe_77"
    assert found(text) == [("USERNAME", "tquillon"), ("USERNAME", "rbanerjee"), ("USERNAME", "jdoe_77")]


def test_login_negatives():
    text = ("The login details are attached. Please login using your username. The login page failed. "
            "login is required. login was disabled.")
    assert found(text) == []


def test_card_fragments():
    text = "Paid by Mastercard ending 5521 (exp. 11/27) on 3 May; Visa debit card ending in 0193."
    assert found(text) == [("CARD", "5521"), ("CARD", "11/27"), ("CARD", "0193")]


def test_card_negatives():
    text = ("the credit period ending 2026; the quarter ending 0930 hours; exp. 11/27 of the report; "
            "the year ending 31 March 2026")
    assert found(text) == []


# ---------------------------------------------------------------------------
# legal text stays readable; speed
# ---------------------------------------------------------------------------

def test_legal_paragraph_is_unchanged():
    text = ("Under section 1 of the Land Registration Act 2002 and rule 5 of the Land Registration Rules 2003, "
            "the Court of Appeal in [2014] UKSC 13 held that the title of the Registrar was not in issue. "
            "See 42 U.S.C. § 1983 and Title VII of the Civil Rights Act of 1964.")
    assert found(text) == []


def test_long_text_is_fast():
    unit = ("company number of the title registration passport login sort code VAT reg. acc. bar no. "
            "State Bar of Ohio ARDC SRA notary commission Visa ending exp. 1/2 " * 3) + "\n"
    text = unit * 600  # about 300,000 characters of label words with no value
    t = time.perf_counter()
    assert found(text) == []
    assert time.perf_counter() - t < 5.0
