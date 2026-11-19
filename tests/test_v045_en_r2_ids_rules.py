"""0.4.5 round 2 (group "ids"): identifiers after a cue, by kind (K08, K09, K11, K12, K13, K15 of the round 2
worklist). Every case of POSITIVE is left readable by the round 1 engine (45af1d1, RAN) and is masked whole here;
the cases of KEEP_ALIVE were already masked by round 1 and only guard against a loss; every negative case is ordinary English legal or business text that must come out unchanged. All values, names, firms and
places are invented. Sources of the formats: county recorder practice and UCC Article 9 filing offices, assessor
parcel numbers, Land and Property Services NI and Tailte Eireann folios, Companies House prefixes, the Charity
Commissions and OSCR, FMCSA, the FCA register, Acas early conciliation, DAERA and RPA holdings, DVLA INF104, the
Irish index marks, the ABA routing number, NS&I holder numbers, platform user names."""
from __future__ import annotations

import re

import pytest

from ragbase_shield.engine import Masker, MemoryStore


def masked(text: str) -> str:
    return Masker(MemoryStore(locale="en"), locale="en", language="en", use_ner=False).mask(text).text


def assert_gone(value: str, out: str, text: str) -> None:
    """The whole value is gone, and no piece of 3 or more characters of it is left (a piece may stay only as
    often as the rest of the text holds it: "04/18/2022" keeps its year)."""
    assert value not in out, out
    rest = text.replace(value, " ")
    for piece in re.split(r"[\s\-/*]+", value):
        if len(piece) >= 3:
            assert out.count(piece) <= rest.count(piece), (piece, out)

POSITIVE = [
    # K09 land and filing records
    ("K09", "The grant deed was recorded on 3 February 2025 as Instrument No. 2025-0031847 in the Official Records of Kern County.", ["2025-0031847"]),
    ("K09", "Reception No. 4471902, Arapahoe County Clerk and Recorder.", ["4471902"]),
    ("K09", "The release was recorded under instrument number 2019000123456.", ["2019000123456"]),
    ("K09", "Parcel ID | Owner of record\n14-21-308-017-0000 | the Halvard Trust", ["14-21-308-017-0000"]),
    ("K09", "Subject property: 41 Orchard Rise, Bakersfield (A.P.N. 512-0041-22).", ["512-0041-22"]),
    ("K09", "ASSESSOR'S PARCEL NUMBER: 0217-341-08-00", ["0217-341-08-00"]),
    ("K09", "The condominium unit is Folio No. 30-4109-021-0350 on the county roll.", ["30-4109-021-0350"]),
    ("K09", "The yard is registered on Folio AH40213F of the Register of Freeholders, County Armagh.", ["AH40213F"]),
    ("K09", "THE LANDS COMPRISED IN FOLIOS TY17730 AND TY17731", ["TY17730", "TY17731"]),
    ("K09", "Doc # 2023-0457712 is the trustee's deed upon sale.", ["2023-0457712"]),
    ("K09", "The memorandum of lease was recorded as Document 2021-0100456.", ["2021-0100456"]),
    ("K09", "Deed of Trust dated 6/2/2016, Inst. # 2016-0558120, Clark County.", ["2016-0558120"]),
    ("K09", "The full reconveyance (2018-0442091) was never recorded by the old lender.", ["2018-0442091"]),
    # K08 registers and licences
    ("K08", "Contract with Harlow Fenn Building Services Limited (SC704512) for the roof.", ["SC704512"]),
    ("K08", "The Kittiwake Trust, registered charity no. 1187720, accepts the gift.", ["1187720"]),
    ("K08", "Glenrowan Hospice (Scottish Charity No. SC051882)", ["SC051882"]),
    ("K08", "a gift to the Ballinure Animal Refuge (RCN 20208841)", ["20208841"]),
    ("K08", "Carrier: Redfern Haulage LLC, USDOT #2847719, MC No. 712230.", ["2847719", "712230"]),
    ("K08", "The tractor unit runs under U.S. DOT No. 1904452.", ["1904452"]),
    ("K08", "Contractor's License No. 1034477 (CSLB), classification B.", ["1034477"]),
    ("K08", "Loan originator Dana Whitcombe, NMLS ID 2201945.", ["2201945"]),
    ("K08", "Dr Imelda Rooke, GMC number 7104451, examined the claimant.", ["7104451"]),
    ("K08", "Early conciliation certificate: MU204417/25/09", ["MU204417/25/09"]),
    ("K08", "Notary commission no. GG 410382, expires 2029.", ["GG 410382"]),
    ("K08", "Holding CPH 41/223/0098 and SBI 106733201 were transferred.", ["41/223/0098", "106733201"]),
    # K11 accounts
    ("K11", "The rent goes to the joint account ending in 3317 each month.", ["3317"]),
    ("K11", "The deposit is held with Hartsfield Building Society (40177263).", ["40177263"]),
    ("K11", "Wire to Cobalt Valley Bank, routing 102938475, for credit to the escrow.", ["102938475"]),
    # K13 vehicles and driver licences
    ("K13", "the hire van, a white Transit (MV71 RZK), was clamped on Dock Road", ["MV71 RZK"]),
    ("K13", "the Irish-registered car 212-LH-3307 was in the car park", ["212-LH-3307"]),
    ("K13", "a blue pickup, Ohio tag JKP 4471, left at 9 pm", ["JKP 4471"]),
    ("K13", "Driver: Wes Tolliver, CDL #: A44129087", ["A44129087"]),
    ("K13", "Operator's licence no. OB1188420 (goods vehicles)", ["OB1188420"]),
    # K12 dates of birth
    ("K12", "D.O.B. .......... 04/11/1983", ["04/11/1983"]),
    ("K12", "Date of Birth: | 14 October 1979 | Gender: F", ["14 October 1979"]),
    # K15 handles and domains
    ("K15", "her TikTok handle is kestrel_dances and she posts daily", ["kestrel_dances"]),
    ("K15", "The firm bought the domain name: kestrelbayfinance.example in 2020.", ["kestrelbayfinance.example"]),
    ("K15", "Contact o.fenwick@quillmoor.example. The site quillmoor.example lists the prices.", ["quillmoor.example"]),
]

# Already masked by round 1 (45af1d1): kept as keep-alive cases, they do not show a round 2 change.
KEEP_ALIVE = [
    ("K09", "Lender filed UCC-1 filing no. 20250417339 against the inventory.", ["20250417339"]),
    ("K09", "See the financing statement file no. 24-0031188721 at the Secretary of State.", ["24-0031188721"]),
    ("K08", "Supplier: Ballyreagh Feeds Ltd (company no. NI604418)", ["NI604418"]),
    ("K08", "Authorised by the FCA, Firm Reference Number 912044.", ["912044"]),
    ("K11", "Savings a/c ending ****2291 shows the transfer.", ["****2291"]),
    ("K11", "Registrar letter: shareholder reference 0044718823, 1,200 shares.", ["0044718823"]),
]

NEGATIVE = [
    "The bundle has 400 pages; see Document No. 3 at tab 12.",
    "Under UCC § 9-317 a security interest is subordinate; see also UCC 1-201(b)(35).",
    "The licence fee is £12,500 per year under licence number 3 of the agreement.",
    "Statutory Instrument No. 2019/1234 applies; see also S.I. No. 123 of 2026.",
    "Commission Regulation (EU) No 1234/2010 and Directive 2014/65/EU apply.",
    "FY25 AND FY26 RESULTS",
    "The accounting period ending 2026 closed with a profit.",
    "the account ending 2026 is a year-end account",
    "The routing of 2,000 calls through the switch was slow.",
    "The DOT regulations in 49 CFR 391 apply to drivers.",
    "Enter your PIN 1234 at the till.",
    "See folio 12 of the bundle and folios 14 to 18.",
    "[2019] EWCA Civ 1234 and Companies Act 2006, section 1066.",
    "The price tag 2026 edition sold out.",
    "The record holder no. 3 in the register is a trust.",
    "Article 9 of the UCC governs; the 2014 deed (recorded 2015) is old.",
    "The 2019-2020 tax year and the 2021-22 budget were filed.",
    "Permit number 4 of the planning consent covers the shed.",
    "The ISO No. 9001 standard and BS No. 12345 apply.",
    "The lease runs from 2016-05-01 to 2026-04-30.",
    "He is a member of the RICS since 2004 and of the GMC since 1999.",
    "Ltd (2019) and Bank (2020) results were filed.",
    "the charity paid 25000 pounds in 2024",
]


@pytest.mark.parametrize("kind,text,values", POSITIVE)
def test_masked_whole(kind, text, values):
    out = masked(text)
    for v in values:
        assert_gone(v, out, text)


@pytest.mark.parametrize("kind,text,values", KEEP_ALIVE)
def test_keep_alive_masked_whole(kind, text, values):
    out = masked(text)
    for v in values:
        assert_gone(v, out, text)


@pytest.mark.parametrize("text", NEGATIVE)
def test_ordinary_text_unchanged(text):
    assert masked(text) == text


def test_same_value_masked_again_in_a_schedule():
    """K11 rule: a value found once by a cue is masked where it is written the same way again (a schedule cell)."""
    text = ("The savings sit with Quarrymoor Mutual Credit Union Ltd (account no. 66104927), opened in 2011.\n"
            "Schedule of assets\nQuarrymoor Mutual Credit Union    66104927     £12,000.00\n"
            "A total of 66104927.50 is not the same token.")
    out = masked(text)
    assert "66104927 " not in out and "66104927\n" not in out, out
    assert out.count("ACCOUNT_") >= 2, out


def test_recorder_number_in_a_title_schedule():
    """K09: a recorder number in a "Doc. no." column of an exceptions table, and in a recording text with no label
    next to it."""
    text = ("EXCEPTIONS\n| Exception | Doc. no. | Recorded |\n"
            "| Utility easement to the county | 2007-0311284 | 11 June 2007 |\n"
            "| Covenants, conditions and restrictions | 1996-0042217 | 2 May 1996 |\n"
            "The grantor reserved the mineral rights by the deed 2011-0920471, the fee is $2,400.00.")
    out = masked(text)
    for v in ("2007-0311284", "1996-0042217", "2011-0920471"):
        assert_gone(v, out, text)
    assert "$2,400.00" in out and "11 June 2007" in out


def test_dob_with_dot_leaders_and_a_cell_bar():
    out = masked("Applicant ...... Ines Calloway\nBirth date ........ 14 February 1966   Aged 58\n"
                 "Section 2(c) Date of birth: | 30/01/1958\n")
    assert "14 February 1966" not in out and "30/01/1958" not in out, out
    assert "Aged 58" in out


def test_driver_licence_after_dot_leaders_and_a_holder_name():
    out = masked("Driver licence no. ......... 77310452 (OK)   valid to 2031\n"
                 "She showed her Nevada driver license (Corinne: N5520114).")
    assert "77310452" not in out and "N5520114" not in out, out
    assert "Corinne" in out or "PERSON_" in out
