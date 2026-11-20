"""v0.4.5 round 2 (group addr): address forms of the UK, Ireland and the US.

Rules and their sources:
- sub-building parts before the street: Royal Mail PAF sub-building names ("Ground Floor and Basement", "Lower
  Ground Floor", "First Floor Rear"), the Edinburgh tenement flat position ("1F1", "GF2"), the Glasgow form
  floor/position ("Flat 2/1"), unit numbers with a dot ("Suite 5.02"), and all the USPS Publication 28 appendix C2
  designators (Lot, Space, Trailer, Hangar, Pier, Slip, Department, Penthouse; Basement, Rear, Lobby with no number);
- the Scottish Legal Post box, written like a DX ("LP 44 Edinburgh 2");
- USPS Publication 28: rural routes and highway contract routes with a box, overseas military addresses
  (APO / FPO / DPO), grid addresses, fractional and Wisconsin grid house numbers, Puerto Rico urbanizations;
- a bar with a space on each side is a line break of a one-line letterhead address;
- a house name with a building word before a numbered street ("The Granary, 31 Quarry Loke, Holt");
- regional street words of Ordnance Survey and Royal Mail road names (Vennel, Wynd, Batch, Loke, Twitten, Chare,
  Ginnel, Loan, Lawns, Chase...), the common nouns among them only with a town, a postcode or an address cue;
- the localities after a street with no postcode (PAF order: locality, post town, county), up to the last one.

Every name, street, town and code here is invented (UK postcodes in the unused ZZ inward range, Eircode routing key
X99, US ZIP codes of the 99xxx range or of test use). The rules run only on English text."""
from __future__ import annotations

import pytest

from ragbase_shield.engine import Masker, MemoryStore
from ragbase_shield.engine import detectors as det
from ragbase_shield.engine.detectors import detect_structured


def found(text: str) -> list[str]:
    return [s.value for s in detect_structured(text, det.detect_candidates_en(text)) if s.kind == "ADDRESS"]


def masked(text: str, language: str = "en", locale: str = "en") -> str:
    m = Masker(MemoryStore(locale=locale), locale=locale, use_ner=False, language=language)
    return m.mask(text).text


# --- a. sub-building parts before the street (Royal Mail PAF, USPS Publication 28 C2) ------------------------


@pytest.mark.parametrize("text,value", [
    ("Premises: FIRST FLOOR AND MEZZANINE, 52 Tolbooth Wynd, Kirkcaldy KY99 9ZZ (title)",
     "FIRST FLOOR AND MEZZANINE, 52 Tolbooth Wynd, Kirkcaldy KY99 9ZZ"),
    ("Lower Ground Floor, 9 Rodney Place, Clifton, Bristol BS99 9ZZ",
     "Lower Ground Floor, 9 Rodney Place, Clifton, Bristol BS99 9ZZ"),
    ("let of the Ground and First Floors, 18 Kettle Lane, Ware SG99 9ZZ.",
     "Ground and First Floors, 18 Kettle Lane, Ware SG99 9ZZ"),
    ("First Floor Rear, 3 Tanner Row, York YO99 9ZZ", "First Floor Rear, 3 Tanner Row, York YO99 9ZZ"),
    ("Address: Suite 3.04, 18 Copperfield Yard, London EC9 9ZZ", "Suite 3.04, 18 Copperfield Yard, London EC9 9ZZ"),
    ("He lives at Flat 2/1, 14 Cathcart Street, Glasgow G99 9ZZ.", "Flat 2/1, 14 Cathcart Street, Glasgow G99 9ZZ"),
    ("the flat at 2F2, 8 Marchmont Vennel, Edinburgh EH99 9ZY.", "2F2, 8 Marchmont Vennel, Edinburgh EH99 9ZY"),
    ("GF1, 40 Easter Road, Edinburgh EH99 9ZX", "GF1, 40 Easter Road, Edinburgh EH99 9ZX"),
    ("Upper Ground Floor Rear, 9 Gower Mews, Bath BA99 9ZZ", "Upper Ground Floor Rear, 9 Gower Mews, Bath BA99 9ZZ"),
    ("Plot 14, 2 Meadow Rise, Didcot OX99 9ZZ", "Plot 14, 2 Meadow Rise, Didcot OX99 9ZZ"),
])
def test_sub_building_before_street(text: str, value: str) -> None:
    assert value in found(text)


def test_edinburgh_flat_position_in_brackets_without_postcode() -> None:
    out = masked("Mr Pell, who owns the upper flat (3F1, 6 Sciennes Vennel), came down.")
    assert "3F1" not in out and "Vennel" not in out


@pytest.mark.parametrize("text,value", [
    ("Send it to 1400 Ridge Road, Lot 12, Wheatfield, KS 99901.", "1400 Ridge Road, Lot 12, Wheatfield, KS 99901"),
    ("He rents 55 Sage Trail Trlr 7, Tumbleweed, NV 89999.", "55 Sage Trail Trlr 7, Tumbleweed, NV 89999"),
    ("Mail: 300 Harbor Way Slip 9, Port Edwin, ME 04999", "300 Harbor Way Slip 9, Port Edwin, ME 04999"),
    ("at 4275 Desert Bloom Rd Spc 14, Mesa Verde, AZ 85999", "4275 Desert Bloom Rd Spc 14, Mesa Verde, AZ 85999"),
    ("Office: 77 Grant Ave Ste 5.10, Orchard City, CA 95999", "77 Grant Ave Ste 5.10, Orchard City, CA 95999"),
])
def test_usps_secondary_designators(text: str, value: str) -> None:
    assert value in found(text)


# --- b. Legal Post box (Scotland), like a DX ---------------------------------------------------------------


@pytest.mark.parametrize("text,value", [
    ("Brodie Muir, 4 Cotter Wynd, Edinburgh EH99 9ZY, LP 44 Edinburgh 2\nTel", "LP 44 Edinburgh 2"),
    ("Hay & Nairn | 2 Quay Street, Dundee DD99 9ZZ | LP 7 Dundee 1", "LP 7 Dundee 1"),
    ("LP-12, Glasgow 3", "LP-12, Glasgow 3"),
])
def test_legal_post_box(text: str, value: str) -> None:
    assert value in found(text)


@pytest.mark.parametrize("text", [
    "The fund invested through Harbour Capital LP 12 Months ago.",
    "Kestrel Ventures, LP 12 Months Report was filed.",
    "She sold the LP 33 Records collection.",
    "Ridgeway Growth Fund II, LP: 2026 annual accounts.",
])
def test_legal_post_box_negatives(text: str) -> None:
    assert not any(v.startswith("LP") for v in found(text))


# --- c. US rural routes, military, grid, fractions, Puerto Rico (USPS Publication 28) ----------------------


@pytest.mark.parametrize("text,value", [
    ("principal place of business is RR 2 Box 448, Westfield, TX 79999.", "RR 2 Box 448, Westfield, TX 79999"),
    ("Mail to Rural Route 4, Box 17A, Pell City, AL 35999", "Rural Route 4, Box 17A, Pell City, AL 35999"),
    ("HC 68 Box 23, Elkhorn, NE 68999", "HC 68 Box 23, Elkhorn, NE 68999"),
    ("Highway Contract Route 2 Box 9, Dry Fork, WY 82999", "Highway Contract Route 2 Box 9, Dry Fork, WY 82999"),
    ("R.R. 1 Box 302, Millbrook, NY 12999", "R.R. 1 Box 302, Millbrook, NY 12999"),
])
def test_rural_routes(text: str, value: str) -> None:
    assert value in found(text)


@pytest.mark.parametrize("text", [
    "See rr 2 and 3 of the Civil Procedure Rules.",
    "Take Route 66 to the coast.",
    "The RR 3 schedule applies to box trucks.",
])
def test_rural_route_negatives(text: str) -> None:
    assert found(text) == []


@pytest.mark.parametrize("text,value", [
    ("Write to PSC 1234, Box 5678, APO AE 09021 now.", "PSC 1234, Box 5678, APO AE 09021"),
    ("Unit 2050 Box 4190\nAPO AP 96278", "Unit 2050 Box 4190\nAPO AP 96278"),
    ("CMR 450 Box 12, APO AE 09099", "CMR 450 Box 12, APO AE 09099"),
    ("USS Brightwater (DDG 99), FPO AP 96601", "USS Brightwater (DDG 99), FPO AP 96601"),
])
def test_military_addresses(text: str, value: str) -> None:
    assert value in found(text)


@pytest.mark.parametrize("text,value", [
    ("Located at 842 E 1700 S, Salt Lake City, UT 84105.", "842 E 1700 S, Salt Lake City, UT 84105"),
    ("Mailing address: 123 1/2 Elm Street, Smalltown, OH 45999", "123 1/2 Elm Street, Smalltown, OH 45999"),
    ("The farm is at N89W16758 Appleton Ave, Menomonee Falls, WI 53051.",
     "N89W16758 Appleton Ave, Menomonee Falls, WI 53051"),
    ("URB Las Gladiolas 150 Calle A, San Juan, PR 00926", "URB Las Gladiolas 150 Calle A, San Juan, PR 00926"),
])
def test_us_number_forms(text: str, value: str) -> None:
    assert value in found(text)


def test_grid_numbers_alone_stay_readable() -> None:
    assert found("Row 3: 100 North 200 East and 50 West.") == []


# --- d. one-line letterhead with bars, house names, street words, localities -------------------------------


def test_bar_letterhead_is_one_address() -> None:
    text = "BRAMBLE QUINN LLP\n800 Harbor Point Mall | Suite 210 | Fresno, CA 93799\nwww.example.com"
    assert "800 Harbor Point Mall | Suite 210 | Fresno, CA 93799" in found(text)


def test_bar_letterhead_keeps_the_firm_and_its_office_town_out() -> None:
    text = "Tallis Wyn Llanelli | 6 Heol Draenog, Llanelli SA99 9ZZ | 01554 000000"
    assert "6 Heol Draenog, Llanelli SA99 9ZZ" in found(text)
    assert not any("Tallis" in v for v in found(text))


@pytest.mark.parametrize("text,value", [
    ("2. You inspected The Granary, 31 Quarry Loke, Holt, on 3 August 2026 for us.",
     "The Granary, 31 Quarry Loke, Holt"),
    ("the subjects at 6 Netherbow Wynd, Musselburgh registered in the Land Register",
     "6 Netherbow Wynd, Musselburgh"),
    ("Mr Hale lives at 41 Kingfisher Chase, Thornbury, Bristol with his wife.",
     "41 Kingfisher Chase, Thornbury, Bristol"),
    ("Their office is at 12 Main Street, Dingle, Co. Kerry.", "12 Main Street, Dingle, Co. Kerry"),
    ("She moved to 9 Tinker's Loke, Aylsham, Norfolk.", "9 Tinker's Loke, Aylsham, Norfolk"),
    ("He lives at 3 Bellows Twitten, Lewes.", "3 Bellows Twitten, Lewes"),
    ("Property: 87 Juniper Bend Rd., Paso Lindo (lot 4)", "87 Juniper Bend Rd., Paso Lindo"),
    ("They live at 27 Oakfield Lawns, Naas, Co. Kildare.", "27 Oakfield Lawns, Naas, Co. Kildare"),
])
def test_streets_and_localities(text: str, value: str) -> None:
    assert value in found(text)


def test_long_prose_line_reads_the_unit_before_the_street() -> None:
    lead = "We walked along the lane and noted the state of the wall for the schedule of dilapidations. " * 4
    text = lead + "Harlow and Pike trade from Shop 4, Kestrel Business Park, Rosyth KY99 9ZW, tel. 01383 000000."
    assert "Shop 4, Kestrel Business Park, Rosyth KY99 9ZW" in found(text)


# --- e. legal and ordinary text stays readable --------------------------------------------------------------


@pytest.mark.parametrize("text,kept", [
    ("The property known as 9 Birch Way, Ridgeford, Folio No. 6083, is the subject.", "Folio No. 6083"),
    ("The claim under 12 Main Street, Dingle, Monday was listed.", "Monday"),
    ("The 3 Next Steps for the board are listed below.", "3 Next Steps"),
    ("Clause 4 Gate Fees apply to every load.", "4 Gate Fees"),
    ("Schedule 2 Approach to valuation", "Schedule 2 Approach"),
    ("Rule 12 Ride Along Policy", "Rule 12 Ride"),
    ("The 2 Main Yard workers went home.", "2 Main Yard"),
    ("Grade 2 Mount Pleasant listing", "Grade 2 Mount"),
    ("The tenant, of 4 Ash Chase, Bristol, Ward LJ held, had no claim.", "Ward LJ held"),
    ("The client, of 9 Elm Lawns, Naas, Hogan J found, was absent.", "Hogan J found"),
])
def test_legal_and_ordinary_text_stays_readable(text: str, kept: str) -> None:
    assert kept in masked(text)


def test_courts_and_citations_stay_readable_next_to_new_street_words() -> None:
    text = "[2021] EWHC 12 Chase Bank v Smith; the Court of Session sat at 2 Parliament Square, Edinburgh."
    out = masked(text)
    assert "[2021] EWHC 12" in out and "Court of Session" in out


# --- f. French text is not touched: the masked output is the output of 0.4.4, written out here -------------


@pytest.mark.parametrize("text,expected", [
    ("Le bail porte sur le rez-de-chaussée et le sous-sol du 14 rue des Lilas, 69003 Lyon.",
     "Le bail porte sur le rez-de-chaussée et le sous-sol du ADRESSE_1."),
    ("Le fonds LP 12 Lyon 2 a été cédé.", "Le fonds LP 12 Lyon 2 a été cédé."),
    ("Voir RR 7 Box 52 du dossier, pièce 4.", "Voir RR 7 Box 52 du dossier, pièce 4."),
    ("Il habite 3F1, 8 place Bellecour, Lyon.", "Il habite 3F1, ADRESSE_1, Lyon."),
    ("Le lot 7 Moulin Batch a été livré à Wells, le 3 août.", "Le lot 7 Moulin Batch a été livré à Wells, le 3 août."),
    ("Bureau : 2e étage · 5 avenue Foch • 75016 Paris", "Bureau : 2e étage · ADRESSE_1 • 75016 Paris"),
    ("Le Housing Act, Kent et Clare sont cités par M. Durand, 12 rue Verte, Nantes, Code civil.",
     "Le Housing Act, Kent et Clare sont cités par M. PERSONNE_A, ADRESSE_1, Nantes, Code civil."),
    ("Adresse : 1675 State Route 18, Millbury, OH 43999", "Adresse : 1675 State Route 18, Millbury, OH 43999"),
    ("Le navire USNS Mercure (T-AH 3), FPO AP 96601 a accosté.",
     "Le navire IDENT_1 (T-AH 3), FPO AP 96601 a accosté."),
    ("Le cabinet Ardent Partners, LP 2 Holdings, a signé le 3 mai 2026.",
     "Le cabinet SOCIETE_A, LP 2 Holdings, a signé le 3 mai 2026."),
])
def test_french_text_unchanged(text: str, expected: str) -> None:
    assert masked(text, language="fr", locale="fr") == expected


# --- g. speed: the new rules stay linear on hostile text ----------------------------------------------------


def test_new_rules_are_fast_on_hostile_text():
    import time

    from ragbase_shield.engine import detectors_addr_en as ad

    for text in (" " * 200_000 + "| Suite 4 | Fresno, CA 93799", "RR 1 " * 30000, "APO AE " * 30000,
                 "PSC 1 Box 2 " * 20000 + "APO AE 09999", "12 E 100 " * 30000, "URB Ab " * 30000,
                 "12 Oak Lane" + ", Ab Cd" * 30000, "LP 1 Ab " * 30000, "1F1 " * 50000,
                 "Ground and First Floor and " * 8000, "12 Ab Cd Ef Gh Ij Loan " * 10000):
        t0 = time.perf_counter()
        list(det._find_address_en_parts(text))
        list(det._find_address_us(text))
        for f in ad.DETECTORS_ADDR_EN:
            list(f(text))
        assert time.perf_counter() - t0 < 3.0, text[:30]


def test_locality_chain_stops_before_an_abbreviation():
    text = "Mail to 88 Pelican Way West, Suite 12, St. Augustine, FL 32999 today."
    assert not any(v.endswith(", St") for v in found(text))
