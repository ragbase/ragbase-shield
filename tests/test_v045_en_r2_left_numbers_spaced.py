"""0.4.5 round 2 close-out (numbers, references, addresses), point M5: reference values written with spaces.

After a number marker ("no.", "number"), police forces, insurers and courts print the series letters apart from
the number ("Accident report no. ARN 2026/4471"), and carriers print a tracking number in groups ("1Z 999 AA1 01
2345 6784", UPS; "9400 1118 ...", USPS; "AK 1234 5678 9GB", UPU S10). Before, the value stayed readable or only its
first group was masked. Now the value is one reference, masked whole. A public instrument, a currency amount and a
date after the same labels stay readable. Invented values.
"""
from __future__ import annotations

import pytest

from ragbase_shield.engine import Masker, MemoryStore


def _spans(text: str, lang: str = "en"):
    res = Masker(MemoryStore(locale=lang), locale=lang, use_ner=False).mask(text)
    return [(s.kind, text[s.start:s.end]) for s in res.spans]


@pytest.mark.parametrize("text, value", [
    ("Accident report no. ARN 2026/4471 was filed by the officer.", "ARN 2026/4471"),
    ("Incident number INC 25/00871 refers.", "INC 25/00871"),
    ("Crime reference number NK 44/17882 was given.", "NK 44/17882"),
    ("Incident no. LCN 2025-0071882 is open.", "LCN 2025-0071882"),
    ("File No. HB 2026/118 (see section 12).", "HB 2026/118"),
    ("Tracking number: 1Z 999 AA1 01 2345 6784 was delivered.", "1Z 999 AA1 01 2345 6784"),
    ("Tracking no. 9400 1118 9922 3301 4471 02 was scanned.", "9400 1118 9922 3301 4471 02"),
    ("Royal Mail tracking no. AK 1234 5678 9GB signed for.", "AK 1234 5678 9GB"),
    ("Your tracking number is 9400 1118 9922 3301 4471 02 and the parcel left.", "9400 1118 9922 3301 4471 02"),
])
def test_value_with_spaces_is_one_reference(text, value):
    assert _spans(text) == [("CASE_REF", value)]


def test_tracking_value_stops_before_the_next_words():
    text = "Tracking number: 1Z 999 AA1 01 2345 6784 UPS Ground was delivered."
    assert _spans(text) == [("CASE_REF", "1Z 999 AA1 01 2345 6784")]


@pytest.mark.parametrize("text", [
    "Order No. SI 2026/1234 was made by the Minister.",
    "Claim No. USD 250000 is the value in issue.",
    "Report no. 14 March 2025 was late.",
    "Report No. 12/2025 refers to the audit.",
    "Tracking no. 12 March 2026 is the date of the note.",
    "Report no. QA 12 is short.",
])
def test_public_instruments_amounts_and_dates_stay_readable(text):
    assert _spans(text) == []


def test_french_text_is_not_read_by_this_rule():
    text = "Le rapport no. ARN 2026/4471 a été déposé."
    assert not any(k == "CASE_REF" and v == "ARN 2026/4471" for k, v in _spans(text, "fr"))


@pytest.mark.parametrize("text, value", [
    ("The claim number, if already assigned, appears to be XK-CLM-25-07731.", "XK-CLM-25-07731"),
    ("The policy number, as we understand it, is believed to be HPL-7741-0098-Q.", "HPL-7741-0098-Q"),
    ("The file number, in our records, reads QTR-55102/7.", "QTR-55102/7"),
])
def test_value_joined_to_its_label_by_a_verb_is_masked(text, value):
    assert _spans(text) == [("CASE_REF", value)]


@pytest.mark.parametrize("text", [
    "The loan number, if any, is 2026.",
    "The order number, as amended, is 12 and the claim number is unknown.",
    "The case number, which the court gave, appears to be straightforward.",
    "The claim number, if already assigned, appears to be Schedule 2 of the Act.",
    "We refer to GH-PMP-24-00912 in our earlier letter about the pump.",
])
def test_plain_words_and_numbers_after_the_verb_stay_readable(text):
    assert _spans(text) == []


def test_letter_reference_with_full_stops_is_one_reference():
    text = "Our reference: QTR.ab.60583/3\nWe write further to the call."
    assert _spans(text) == [("CASE_REF", "QTR.ab.60583/3")]
    assert _spans("Our reference: QTR.ab\nWe write further.") == []
