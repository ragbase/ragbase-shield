"""v0.4.5 round 2 (group addr), repair after the review: each test shows one defect the review found.

B1  the chain of localities after a street with no postcode: a 2nd or 3rd locality must be a county ("Co. X",
    "County X" or a name of the public county lists); a statute, a defined term, a role, a court term or a public
    body is never a locality.
B3  more address forms of the public standards: Puerto Rico addresses in USPS capitals on three lines, numbered
    highways and roads (USPS Publication 28 section 23), the middle dot and the bullet as letterhead line breaks,
    "Rear of" before a house number (HM Land Registry property descriptions), "Bank" as a street word, a ship hull
    number with a hyphen.
S1  "LP" after a firm name and a comma is a limited partnership, not a Legal Post box.
S2  "Route 9, Box 14" and "RD 2 Box 7" need a town and state or an address cue.
S3  map coordinates are not a grid address.
S4  a fraction house number needs the state and ZIP or an address cue.
S5  "DX 100, Camera" is a product list.
S6  the Publication 28 designators Office, Key and Stop.
S7  "First & Second Floors, 3 Bank Street, ..." is one address.

Every name, street, town and code here is invented (UK postcodes in the unused ZZ inward range, US ZIP codes of the
99xxx range or test use)."""
from __future__ import annotations

import pytest

from ragbase_shield.engine import Masker, MemoryStore
from ragbase_shield.engine import detectors as det
from ragbase_shield.engine.detectors import detect_structured


def found(text: str) -> list[str]:
    return [s.value for s in detect_structured(text, det.detect_candidates_en(text)) if s.kind == "ADDRESS"]


def masked(text: str) -> str:
    m = Masker(MemoryStore(locale="en"), locale="en", use_ner=False, language="en")
    return m.mask(text).text


# --- B1: legal text after a street with no postcode stays readable -------------------------------------------


@pytest.mark.parametrize("text,kept", [
    ("The tenant of 12 Oak Lane, Leeds, Housing Act, section 21 notice was served.", "Housing Act"),
    ("He lived at 14 Birch Close, Reading, Data Protection Act, was cited.", "Data Protection Act"),
    ("The member of 8 Larch Row, Derby, Companies Act, s.994 petition failed.", "Companies Act"),
    ("Served at 3 Elm Road, York, Michaelmas Term.", "Michaelmas Term"),
    ("Served at 3 Elm Road, York, Easter term applies.", "Easter term"),
    ("The buyer of 5 Fern Way, Croydon, Purchase Price.", "Purchase Price"),
    ("The tenant of 5 Fern Way, Croydon, Data Controller, agreed.", "Data Controller"),
    ("The owner of 2 Ash Grove, Wakefield, West Yorkshire, Agreement, dated 3 May 2026.", "Agreement"),
    ("The claimant of 2 Ash Grove, Hull, Universal Credit, was paid.", "Universal Credit"),
    ("The claimant of 2 Ash Grove, Hull, Statutory Sick Pay, was paid.", "Statutory Sick Pay"),
    ("The client of 2 Ash Grove, Hull, HM Revenue and Customs, wrote.", "HM Revenue and Customs"),
    ("The tenant of 6 Mill Lane, Housing Act.", "Housing Act"),
])
def test_legal_text_after_a_street_stays_readable(text: str, kept: str) -> None:
    assert kept in masked(text)


@pytest.mark.parametrize("text,value", [
    ("She lives at 4 Hop Lane, Ashford, Kent and works in town.", "4 Hop Lane, Ashford, Kent"),
    ("He lives at 7 Mill Road, Ballymena, County Antrim on 3 May 2026.", "7 Mill Road, Ballymena, County Antrim"),
    ("They let 22 Quarry Brae, Lanark, Lanarkshire to him.", "22 Quarry Brae, Lanark, Lanarkshire"),
    ("Post it to 9 Ferry Road, Ennis, Clare.", "9 Ferry Road, Ennis, Clare"),
])
def test_a_county_ends_the_chain(text: str, value: str) -> None:
    assert value in found(text)


@pytest.mark.parametrize("text", [
    "He lives at 9 Ferry Road, Leeds, Clare and I went there.",
    "He lives at 9 Ferry Road, Leeds, Morley Estates, the landlord.",
])
def test_a_second_place_that_is_no_county_stays_out(text: str) -> None:
    assert "9 Ferry Road, Leeds" in found(text)
    assert not any(v.startswith("9 Ferry Road, Leeds,") for v in found(text))


# --- B3: more forms of the public standards ---------------------------------------------------------------


@pytest.mark.parametrize("text,value", [
    ("URB VILLA ESPERANZA\n18 CALLE 7\nPONCE PR 00698", "URB VILLA ESPERANZA\n18 CALLE 7\nPONCE PR 00698"),
    ("COND TORRE DEL SOL APT 804\n250 AVE LAS PALMAS\nSAN JUAN PR 00907",
     "COND TORRE DEL SOL APT 804\n250 AVE LAS PALMAS\nSAN JUAN PR 00907"),
])
def test_puerto_rico_three_lines(text: str, value: str) -> None:
    assert value in found(text)


@pytest.mark.parametrize("text,value", [
    ("Office: 1675 State Route 18, Millbury, OH 43999.", "1675 State Route 18, Millbury, OH 43999"),
    ("Site: 2385 FM 2920 Rd E, Spring, TX 77999", "2385 FM 2920 Rd E, Spring, TX 77999"),
    ("Mail to 640 US Highway 12, Lodi, WI 53999", "640 US Highway 12, Lodi, WI 53999"),
    ("Mail to 35 County Road 112, Fairview, AL 35999", "35 County Road 112, Fairview, AL 35999"),
    ("Yard: 88 Highway 61 N, Cleveland, MS 38999", "88 Highway 61 N, Cleveland, MS 38999"),
])
def test_numbered_highways(text: str, value: str) -> None:
    assert value in found(text)


@pytest.mark.parametrize("text", [
    "Take State Route 9 north for 12 miles.",
    "The 1999 State Route 9 plan was dropped.",
    "Interstate 80 was closed at mile 12.",
])
def test_highway_without_town_stays_readable(text: str) -> None:
    assert found(text) == []


@pytest.mark.parametrize("text,value", [
    ("4 Ainslie Place · Edinburgh EH99 9ZZ", "4 Ainslie Place · Edinburgh EH99 9ZZ"),
    ("Unit 7 • 31 Mill Wharf • Leeds LS99 9ZZ", "Unit 7 • 31 Mill Wharf • Leeds LS99 9ZZ"),
    ("Rear of 22 Church Street, Thirsk YO99 9ZZ", "Rear of 22 Church Street, Thirsk YO99 9ZZ"),
    ("Rear of 3 Bridge End, Hexham NE99 9ZZ", "Rear of 3 Bridge End, Hexham NE99 9ZZ"),
    ("Title: Land to the rear of 5 Mill Road, Thirsk YO99 9ZY", "Land to the rear of 5 Mill Road, Thirsk YO99 9ZY"),
    ("6 Moor Bank, Stoke-on-Trent ST99 9ZZ", "6 Moor Bank, Stoke-on-Trent ST99 9ZZ"),
    ("USNS Harvest Moon (T-AKE 14), FPO AP 96670", "USNS Harvest Moon (T-AKE 14), FPO AP 96670"),
])
def test_more_uk_and_military_forms(text: str, value: str) -> None:
    assert value in found(text)


def test_rear_in_prose_is_not_joined() -> None:
    assert not any(v.startswith("rear") for v in found("He parked at the rear of 14 Mill Road, Thirsk YO99 9ZZ."))


# --- S1 to S7 ---------------------------------------------------------------------------------------------


@pytest.mark.parametrize("text", [
    "Granite Ridge Partners, LP 2 Holdings, the Buyer, signed.",
    "Ash Fund, LP 3 Series, closed.",
    "Ardent Partners, LP 14 Investors, agreed.",
    "Ardent Fund II, LP 4 London, agreed.",
])
def test_limited_partnership_is_no_legal_post_box(text: str) -> None:
    assert found(text) == []


def test_legal_post_box_after_a_postcode_and_a_comma() -> None:
    assert "LP 9 Perth 2" in found("Gow Rae, 3 Tay Street, Perth PH99 9ZZ, LP 9 Perth 2\nTel")


@pytest.mark.parametrize("text", [
    "It is on Route 9, Box 14 as you know.",
    "RD 2 Box 7 is the label.",
])
def test_weak_rural_route_alone_stays_readable(text: str) -> None:
    assert found(text) == []


@pytest.mark.parametrize("text,value", [
    ("RD 2 Box 7, Mapleton, PA 16999", "RD 2 Box 7, Mapleton, PA 16999"),
    ("Mailing address: Route 3 Box 41", "Route 3 Box 41"),
    ("RR 4 Box 22", "RR 4 Box 22"),
])
def test_rural_route_with_tail_cue_or_strong_word(text: str, value: str) -> None:
    assert value in found(text)


def test_map_coordinates_are_no_grid_address() -> None:
    assert found("The well is located at 40 N 111 W according to the survey.") == []


def test_grid_address_with_cue() -> None:
    assert "1250 West 300 North" in found("The cabin is located at 1250 West 300 North in the valley.")


def test_fraction_in_prose_stays_readable() -> None:
    assert "5 1/2 Mile Run" in masked("He ran the 5 1/2 Mile Run, Boston, last year.")


def test_fraction_with_state_and_zip() -> None:
    assert "17 1/2 Pine Street, Dover, DE 19999" in found("at 17 1/2 Pine Street, Dover, DE 19999")


def test_dx_with_comma_is_no_address() -> None:
    assert found("Equipment list:\nDX 100, Camera") == []


@pytest.mark.parametrize("text,value", [
    ("200 Main St Ofc 4, Ely, NV 89999", "200 Main St Ofc 4, Ely, NV 89999"),
    ("15 Harbor Rd Key 3, Port Lane, ME 04999", "15 Harbor Rd Key 3, Port Lane, ME 04999"),
    ("900 Depot St Stop 12, Rail City, KS 66999", "900 Depot St Stop 12, Rail City, KS 66999"),
])
def test_office_key_stop_designators(text: str, value: str) -> None:
    assert value in found(text)


def test_bank_street_with_two_floors_is_one_address() -> None:
    text = "First & Second Floors, 3 Bank Street, Dundee DD99 9ZZ"
    assert found(text) == [text]
