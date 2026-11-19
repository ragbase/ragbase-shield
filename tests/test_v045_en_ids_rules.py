"""0.4.5 (group "ids"): the rules of ``engine/detectors_en_ids.py`` one by one (format checks, each label family,
speed). Some values here were already caught by another 0.4.4 rule; these tests keep each family of the new module
covered. The proof that 0.4.5 masks what 0.4.4 left readable is in ``test_v045_en_ids_labels.py``.
All numbers, names and places are invented."""
from __future__ import annotations

import time

import pytest

from ragbase_shield.engine import Masker, MemoryStore
from ragbase_shield.engine import detectors as det
from ragbase_shield.engine import detectors_en_ids as en_ids

NEW = {"en_label_id", "vin", "uk_licence", "notary_ny"}


def new_found(text):
    """(kind, value) of the selected candidates that come from the new module."""
    sel = det._select(c for c in det.detect_candidates(text, lang="en") if c.valid)
    return [(c.kind, text[c.start:c.end]) for c in sel if c.detector in NEW]


def masked(text):
    return Masker(MemoryStore(locale="en"), locale="en", language="en", use_ner=False).mask(text).text


def test_registered_for_english_texts_only():
    assert en_ids.find_en_labelled_ids.langs == ("en",)
    assert en_ids.find_en_shaped_ids.langs == ("en",)
    assert all(f in det.DETECTORS for f in en_ids.DETECTORS_EN_IDS)


@pytest.mark.parametrize("text, kind, value", [
    # Companies House, LLP, CRO, VAT
    ("Supplier: Merrow Glass Limited, Company No 06417238, of Leeds", "ID_CODE", "06417238"),
    ("The LLP Number is OC428871 according to the filing.", "ID_CODE", "OC428871"),
    ("incorporated and registered in Scotland under number SC287641", "ID_CODE", "SC287641"),
    ("Tullagh Grain Ltd, CRO 498217, filed its returns late.", "ID_CODE", "498217"),
    ("Our VAT Reg No: GB 284 6153 07, invoice attached", "VAT", "GB 284 6153 07"),
    # land titles
    ("searches against Title No: WYK804412 came back clear", "ID_CODE", "WYK804412"),
    # vehicles
    ("He drove off in a red estate, registration mark FD57 KLU.", "ID_CODE", "FD57 KLU"),
    ("Vehicle identification number: 1M8GDM9AXKP042788", "ID_CODE", "1M8GDM9AXKP042788"),
    # bank details
    ("Remit funds to sort code 60-83-71, acc no 41552870 please.", "ACCOUNT_NUMBER", "60-83-71"),
    ("Remit funds to sort code 60-83-71, acc no 41552870 please.", "ACCOUNT_NUMBER", "41552870"),
    ("Irish NSC 90 14 27 applies.", "ACCOUNT_NUMBER", "90 14 27"),
    # personal ids
    ("The applicant's passport number is 804417265 (expired).", "ID_CODE", "804417265"),
    ("DVLA driving licence number PRICE705127AB9CD on file.", "ID_CODE", "PRICE705127AB9CD"),
    ("PPSN: 7465123TA", "ID_CODE", "7465123TA"),
    ("Unique Taxpayer Reference 98172 64530 for the trust.", "ID_CODE", "98172 64530"),
    # professional numbers
    ("Attorney for the plaintiff (ARDC No. 6315920)", "ID_CODE", "6315920"),
    ("Joan Avery, BBO# 671204, appears for the defendant", "ID_CODE", "671204"),
    ("SRA ID: 815502", "ID_CODE", "815502"),
    # logins
    ("Username: k.marlowe82 (reset on Monday)", "USERNAME", "k.marlowe82"),
])
def test_label_families(text, kind, value):
    assert (kind, value) in new_found(text)


def test_vin_check_digit_without_a_label():
    assert en_ids.vin_check_ok("1M8GDM9AXKP042788")  # the ISO 3779 worked example, check digit "X"
    assert not en_ids.vin_check_ok("1M8GDM9A1KP042788")
    assert new_found("frame stamped 1M8GDM9AXKP042788 near the axle") == [("ID_CODE", "1M8GDM9AXKP042788")]
    assert new_found("frame stamped 1M8GDM9A1KP042788 near the axle") == []


def test_uk_licence_shape_needs_a_real_date_without_a_label():
    assert en_ids.uk_licence_date_ok("753116")       # month 53 = March (woman), day 11
    assert not en_ids.uk_licence_date_ok("713516")   # month 13
    assert new_found("Ref PRICE705127AB9CD held") == [("ID_CODE", "PRICE705127AB9CD")]
    assert new_found("Ref PRICE713527AB9CD held") == []


def test_ny_notary_number_needs_the_notary_word():
    block = "Subscribed before me\nNotary Public, State of New York\nReg. No. 01TA7743105\nCommission ends 2029"
    assert ("ID_CODE", "01TA7743105") in new_found(block)
    assert new_found("Received, filed as 01TA7743105 in the docket") == []


# ---------------------------------------------------------------------------
# Wrong masks of the review: no candidate from the new module
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("text", [
    # standards, citations and placeholders after "registration" or "reg." (NI marks always hold I or Z)
    "registration number ISO 9001 certificate holder",
    "Rule 611 of Reg. NMS 611 was cited.",
    "Registration: TBC 2026",
    # bare "title" and "plate"
    "Title: FY2026 Budget Review",
    "the title AB1234 widget was recalled",
    "the plate EX2019 in the drawings",
    "Exhibit plate AB12345 shows the weld",
    # card brands
    "Her visa ending in 2027 allows her to remain.",
    "Her visa expires 09/2027 and she will apply for leave to remain.",
    "Plaintiffs did not discover the defect before the warranty expires 06/27.",
    # lists stop at a value of another layout
    "company number 07123456 and 120 staff",
])
def test_no_new_candidate_on_ordinary_text(text):
    assert [v for _k, v in new_found(text) if v != "07123456"] == []


def test_list_takes_values_of_the_same_layout_only():
    assert new_found("title numbers GM123456, GM123457 and GM123458") == [
        ("ID_CODE", "GM123456"), ("ID_CODE", "GM123457"), ("ID_CODE", "GM123458")]
    assert new_found("company number 07123456 and 2019 accounts") == [("ID_CODE", "07123456")]


# ---------------------------------------------------------------------------
# Speed: no pattern may blow up on long text
# ---------------------------------------------------------------------------

def test_run_of_card_words_is_fast():
    text = "card " * 20000 + "ending 1234"
    t = time.perf_counter()
    list(en_ids.find_en_labelled_ids(text))
    assert time.perf_counter() - t < 1.0


def test_long_text_is_fast():
    unit = ("company number of the title registration passport login sort code VAT reg. acc. bar no. "
            "State Bar of Ohio ARDC SRA notary commission Visa card debit ending last exp. 1/2 | Co. No. "
            "Solicitors Regulation Authority, car reg plate xx ** " * 3) + "\n"
    text = unit * 500  # about 300,000 characters of label words with no value
    t = time.perf_counter()
    out = list(en_ids.find_en_labelled_ids(text)) + list(en_ids.find_en_shaped_ids(text))
    assert out == []
    assert time.perf_counter() - t < 5.0


def test_half_masked_tax_id_is_masked_whole():
    # 0.4.4 masked only the tail of this EIN ("Account holder tax ID 46-ACCOUNT_1")
    text = "Account holder tax ID 46-2208813"
    out = masked(text)
    assert "46-2208813" not in out and "46-" not in out and "2208813" not in out
    assert "IDENT_" in out
