"""0.4.5 (group "ids"): English identifiers named by a label, checked on the masked output.

Every positive case here is left readable by 0.4.4 (checked against a 0.4.4 install) and must be masked whole by
0.4.5: the value is gone and no piece of it is left. Every negative case is ordinary English legal or business text
that must come out unchanged. All numbers, names, companies and places are invented. The formats follow the
issuers: Companies House, the Irish CRO, HMRC, HM Land Registry, DVLA, the Irish vehicle register, ISO 3779,
Pay.UK, HM Passport Office, the US Department of State, US state licence offices, Irish PPS, IRS, the SRA, state
bars and card schemes (masked card numbers on receipts)."""
from __future__ import annotations

import re

import pytest

from ragbase_shield.engine import Masker, MemoryStore

PREFIX = {"ID_CODE": "IDENT_", "VAT": "VAT_", "ACCOUNT_NUMBER": "ACCOUNT_", "CARD": "CARD_", "USERNAME": "USERNAME_"}


def masked(text: str) -> str:
    m = Masker(MemoryStore(locale="en"), locale="en", language="en", use_ner=False)
    return m.mask(text).text


def assert_gone(value: str, out: str) -> None:
    """The whole value is gone, and no piece of 3 or more characters of it is left."""
    assert value not in out, out
    for piece in re.split(r"[\s\-/]+", value):
        if len(piece) >= 3:
            assert piece not in out, (piece, out)


# ---------------------------------------------------------------------------
# Positive cases: (text, values masked whole, kind of code)
# ---------------------------------------------------------------------------

POSITIVE = [
    # a. company, CRO and SRA numbers: tables, label on the line above, letterheads, commas, lists
    ("| Company no. | 09876543 |", ["09876543"], "ID_CODE"),
    ("Company number\n09876512\nRegistered office: see below", ["09876512"], "ID_CODE"),
    ("Hollins Vale Ltd · Co. Reg. No. 04765213 · VAT applies", ["04765213"], "ID_CODE"),
    ("Co. No. 07654321", ["07654321"], "ID_CODE"),
    ("Registered in England and Wales, No. 01234567", ["01234567"], "ID_CODE"),
    ("The two company numbers are 07123456 and 07123457.", ["07123456", "07123457"], "ID_CODE"),
    ("The Irish arm is listed with the Company Registration Office number 512345.", ["512345"], "ID_CODE"),
    ("Rowan Tate is authorised and regulated by the Solicitors Regulation Authority, number 704418.",
     ["704418"], "ID_CODE"),
    # b. HM Land Registry titles: plural label, bare "title" in brackets or with a land word
    ("The title numbers GM123456 and GM123457 were merged on first registration.", ["GM123456", "GM123457"],
     "ID_CODE"),
    ("The leasehold flat sits under title NK405128 at the registry.", ["NK405128"], "ID_CODE"),
    ("the garage strip (title SY762031) stays with the seller", ["SY762031"], "ID_CODE"),
    # c. vehicles: VRN, car reg, bare reg with a DVLA or Irish mark, dashed US plate, "registration number plate"
    ("VRN: KP68 ZTR", ["KP68 ZTR"], "ID_CODE"),
    ("Car reg. LK21 WPN was clamped.", ["LK21 WPN"], "ID_CODE"),
    ("the van, reg AB12 CDE, was seen", ["AB12 CDE"], "ID_CODE"),
    ("a silver hatchback, Irish reg 12-D-3456, left the yard", ["12-D-3456"], "ID_CODE"),
    ("New York plate number ABC-1234", ["ABC-1234"], "ID_CODE"),
    ("registration number plate BX19 KTE", ["BX19 KTE"], "ID_CODE"),
    ("a white pickup with a Nevada plate QRT6075 at the gate", ["QRT6075"], "ID_CODE"),
    # d. sort codes in a table
    ("| Sort code | 30-90-12 |", ["30-90-12"], "ACCOUNT_NUMBER"),
    # e. passports, licences, US tax numbers
    ("Passport\nNo. 123456789", ["123456789"], "ID_CODE"),
    ("Copies of both passports: 568013472 and 568013473.", ["568013472", "568013473"], "ID_CODE"),
    ("Driver's License: TX 40917725", ["40917725"], "ID_CODE"),
    ("TIN: 98-7654321", ["98-7654321"], "ID_CODE"),
    ("Employer ID No. 12-3456789", ["12-3456789"], "ID_CODE"),
    # g. masked card numbers and expiry dates on receipts
    ("Paid with Visa **** 6390 on the portal.", ["6390"], "CARD"),
    ("Mastercard xxxx-xxxx-xxxx-5100", ["5100"], "CARD"),
    ("Refund to Amex ending in x1004.", ["1004"], "CARD"),
    ("Card: Visa\nExpiry: 04/29", ["04/29"], "CARD"),
    ("Settled by Visa, expiry date 03/2027, on the day of signing.", ["03/2027"], "CARD"),
]


@pytest.mark.parametrize("text, values, kind", POSITIVE)
def test_labelled_value_is_masked_whole(text, values, kind):
    out = masked(text)
    for v in values:
        assert_gone(v, out)
    assert PREFIX[kind] in out, out


# ---------------------------------------------------------------------------
# Negative cases: ordinary English text stays as it is
# ---------------------------------------------------------------------------

NEGATIVE = [
    # bare "title": document fields and product codes
    "Title: FY2026 Budget Review",
    "Title: ISO27001 certification plan",
    "the title AB1234 widget was recalled",
    # bare "plate": drawings and exhibits
    "the plate EX2019 in the drawings",
    "Exhibit plate AB12345 shows the weld",
    # immigration "visa" and the verb "discover" are not card brands; years and dates stay
    "Her visa ending in 2027 allows her to remain.",
    "His student visa, ending 2026, was curtailed.",
    "Her visa expires 09/2027 and she will apply for leave to remain.",
    "Plaintiffs did not discover the defect before the warranty expires 06/27.",
    "The Visa ending 2027 programme was announced.",
    # the law and ordinary words around the labels
    "Title 42 of the U.S. Code, Title VII and Title IX claims; the title of the Act; title to the land passed in 1998.",
    "registration of the charge on 12 March 2024; the registration fee of 40 pounds; see Plate 12A; plate glass.",
    "The login details are attached. Please login using your username. The login page failed.",
    "the company number of staff rose to 120 in 2019; the credit period ending 2026; the year ending 31 March 2026",
    "Under section 994 of the Companies Act 2006 and 42 U.S.C. § 1983, the Court of Appeal in [2011] UKSC 9 ruled.",
    "Two passports were lost and the card was cancelled.",
]


@pytest.mark.parametrize("text", NEGATIVE)
def test_ordinary_text_is_unchanged(text):
    assert masked(text) == text
