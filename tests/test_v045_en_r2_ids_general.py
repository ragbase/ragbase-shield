"""0.4.5 round 2 (group "ids"): the generality check. 40 invented examples of the six kinds, in wordings,
punctuation and regions that are in none of the four development parts, written BEFORE they were run. The first run
caught 37 of 40 (three misses: "Lic. #0K44921", "account ending in x7781", "GitLab (user: ...)"); the rules were
then widened by the issuer and platform grammar, not by these values. The cases of KEEP_ALIVE were already
masked by the round 1 engine (45af1d1, RAN): they guard against a loss, they do not count as round 2 gains. All values
are invented."""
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

BLIND = [
    ("K09", "Recorded 04/18/2022 as Instrument # 2022-0187733, Riverside County Recorder", ["2022-0187733"]),
    ("K09", "DOC NO. 2017-0904412 RECORDED AT REQUEST OF HALVERSON TITLE", ["2017-0904412"]),
    ("K09", "the abstract of judgment (Recording No. 2020-1183402) attaches to the lot", ["2020-1183402"]),
    ("K09", "APN #: 044-210-19", ["044-210-19"]),
    ("K09", "Tax Parcel No. 18-02-401-033", ["18-02-401-033"]),
    ("K09", "PIN: 17-09-122-008-1004 (Cook County)", ["17-09-122-008-1004"]),
    ("K09", "Folio number 48211F, County Kildare", ["48211F"]),
    ("K09", "The site is on folio LY30942 (County Londonderry).", ["LY30942"]),
    ("K09", "UCC Financing Statement Number: 2024-1188902-3", ["2024-1188902-3"]),
    ("K09", "a lien was filed (UCC1 No. 230045118817) in Austin", ["230045118817"]),
    ("K09", "Assignment of Mortgage, recorded under Instrument Number 2015-0077163", ["2015-0077163"]),
    ("K09", "Easement, grantee Coastal Water District, 2003-0211904, affects the rear strip", ["2003-0211904"]),
    ("K08", "Merrow Lane LLP (OC441209), the landlord", ["OC441209"]),
    ("K08", "Northern Ireland charity number NIC104417", ["NIC104417"]),
    ("K08", "The haulier's US DOT number is 3301928.", ["3301928"]),
    ("K08", "Master Electrician License #: ME-41177 (Texas)", ["ME-41177"]),
    ("K08", "Real estate broker, BRE License No. 01987234", ["01987234"]),
    ("K08", "Insurance producer, CA Lic. #0K44921", ["0K44921"]),
    ("K08", "Regulated by the FCA (FRN 784110).", ["784110"]),
    ("K08", "EC Certificate No.: R442018/26/71", ["R442018/26/71"]),
    ("K08", "Herd No. 372114 (Department of Agriculture)", ["372114"]),
    ("K11", "Payments to account ending with 0419 have stopped.", ["0419"]),
    ("K11", "her checking account ending in x7781", ["x7781"]),
    ("K11", "Hollins Vale roll number 004417822", ["004417822"]),
    ("K11", "Premium Bond holder's number 551209874", ["551209874"]),
    ("K13", "The Audi (YD21 KXW) was parked outside", ["YD21 KXW"]),
    ("K13", "Georgia license tag CXR 9104", ["CXR 9104"]),
    ("K13", "D/L No. S530-4417-2291 (FL)", ["S530-4417-2291"]),
    ("K12", "Date of birth (DD/MM/YYYY): ......... 17/03/1990", ["17/03/1990"]),
    ("K12", "DOB: | 2 June 1984", ["2 June 1984"]),
    ("K15", "on GitLab (user: fen-mwarren)", ["fen-mwarren"]),
    ("K15", "the website quarrytopbakes.example went offline", ["quarrytopbakes.example"]),
    ("K15", "email r.holm@tidewaterpartners.example; their portal is tidewaterpartners.example/clients", ["tidewaterpartners.example"]),
]

# Already masked by round 1 (45af1d1): kept as keep-alive cases, they do not show a round 2 change.
KEEP_ALIVE = [
    ("K08", "Tarnside Brewing Company Limited (Company no. 11834927)", ["11834927"]),
    ("K08", "Charity Registration Number: 1093384", ["1093384"]),
    ("K08", "Commission # 2381147, Notary Public - California", ["2381147"]),
    ("K11", "Ridgeline Federal Credit Union (acct. 3349001172)", ["3349001172"]),
    ("K11", "ABA Routing Number 271104489", ["271104489"]),
    ("K13", "VEHICLE: FORD RANGER, REG NV70 PLD", ["NV70 PLD"]),
    ("K13", "Irish reg. 191-D-40921 shown on the CCTV", ["191-D-40921"]),
]


@pytest.mark.parametrize("kind,text,values", BLIND)
def test_blind_example_masked_whole(kind, text, values):
    out = masked(text)
    for v in values:
        assert_gone(v, out, text)


@pytest.mark.parametrize("kind,text,values", KEEP_ALIVE)
def test_keep_alive_masked_whole(kind, text, values):
    out = masked(text)
    for v in values:
        assert_gone(v, out, text)


def test_blind_batch_is_at_least_85_percent():
    caught = sum(all(v not in masked(t) for v in vals) for _, t, vals in BLIND)
    assert caught >= 0.85 * len(BLIND), caught
