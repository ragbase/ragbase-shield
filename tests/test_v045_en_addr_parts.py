"""v0.4.5 English address edges: one address span from its first part to its postcode.

Rules and their sources:
- street words: USPS Publication 28 appendix C1 suffixes, UK thoroughfare words of Royal Mail PAF and Ordnance
  Survey road names, Welsh, Irish and Spanish words that stand before the street name;
- sub-building and building parts: Royal Mail PAF (sub-building name, building name), USPS Publication 28
  appendix C2 (secondary unit designators, "9th Floor");
- county, Eircode (An Post format), Dublin postal districts, DX addresses, US ZIP+4;
- legal text is never an address: OSCOLA neutral citations, court names, legal and document units.

Every name, street, town and code here is invented (UK postcodes in the unused ZZ inward range, Eircode routing
key X99, US ZIP codes of the 99xxx range or of test use only). The English detector runs only on English text."""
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


# --- a. street words ------------------------------------------------------------------------------------------


@pytest.mark.parametrize("text,value", [
    ("He now lives at 21 Thornbury Rise, Kettlewick.", "21 Thornbury Rise, Kettlewick"),
    ("Office at 4 Gallowgate Wynd, Brackhaven ZZ9 9ZZ.", "4 Gallowgate Wynd, Brackhaven ZZ9 9ZZ"),
    ("Flat 2, 9 Corran Brae, Kirkwall KW99 9ZZ (ref", "Flat 2, 9 Corran Brae, Kirkwall KW99 9ZZ"),
    ("Bank: 5 Corrib Quay, Dublin 4, X99 FK7R; tel", "5 Corrib Quay, Dublin 4, X99 FK7R"),
    ("the yard at 30 Salter Wharf, Hullbridge ZZ1 9ZZ.", "30 Salter Wharf, Hullbridge ZZ1 9ZZ"),
    ("He wrote from 61 Pelham Parade, Southwold.", "61 Pelham Parade, Southwold"),
    ("Ms Ivy Tarn of 8 Heol Tregwynt, Radyr, Cardiff CF99 9ZZ, says", "8 Heol Tregwynt, Radyr, Cardiff CF99 9ZZ"),
    ("Tenant: Ms Bright\nYr Hen Ysgol\n4 Lôn Glasfryn\nRhayader\nPowys LD99 9ZZ",
     "Yr Hen Ysgol\n4 Lôn Glasfryn\nRhayader\nPowys LD99 9ZZ"),
    ("Last address: 17 Stryd y Castell, Bangor LL99 9ZZ.", "17 Stryd y Castell, Bangor LL99 9ZZ"),
    ("home at 2 Ffordd Glanrafon, Bala LL99 9ZZ", "2 Ffordd Glanrafon, Bala LL99 9ZZ"),
    ("Office at 18 Camino del Sol, Tucson, AZ 85701.", "18 Camino del Sol, Tucson, AZ 85701"),
    ("ship to 402 Calle Paloma, Las Cruces, NM 88001", "402 Calle Paloma, Las Cruces, NM 88001"),
    ("the store at 77 Avenida Rosales, El Paso, TX 79901.", "77 Avenida Rosales, El Paso, TX 79901"),
    ("our client at 3 Bóthar na Trá, Galway H99 AK2F", "3 Bóthar na Trá, Galway H99 AK2F"),
    ("lives at 15 Willow Creek, Boise, ID 83702.", "15 Willow Creek, Boise, ID 83702"),
])
def test_street_words_give_the_whole_address(text, value):
    assert value in found(text)


def test_street_with_no_listed_word_is_read_before_a_postcode():
    # Royal Mail PAF order: the part with the house number before the town is the street, whatever its last word
    assert "77 Saltmarsh Reach, 12th Floor, Chicago, IL 60601-1234" in found(
        "Office: 77 Saltmarsh Reach, 12th Floor, Chicago, IL 60601-1234.")
    assert "Bramble Cottage, 3 Kingsmead Shute, Ludlow, Shropshire SY99 9ZZ" in found(
        "Property: Bramble Cottage, 3 Kingsmead Shute, Ludlow, Shropshire SY99 9ZZ\n")


# --- b. sub-building and building parts ----------------------------------------------------------------------


@pytest.mark.parametrize("text,value", [
    ("She lives at Flat 7, 19 Marrowby Road, Hessleton, Leeds LS99 9ZZ and works there.",
     "Flat 7, 19 Marrowby Road, Hessleton, Leeds LS99 9ZZ"),
    ("ACME LLP\t2nd Floor, Tidemark House, 40 Tidewell Street, Exeter EX99 9ZZ\nOur ref",
     "2nd Floor, Tidemark House, 40 Tidewell Street, Exeter EX99 9ZZ"),
    ("Apartment 12, 8 Quarry Lane\nHebden\nHalifax HX99 9ZZ", "Apartment 12, 8 Quarry Lane\nHebden\nHalifax HX99 9ZZ"),
    ("Studio 8, 11 Ferrier Wharf, Gloucester GL99 9ZZ", "Studio 8, 11 Ferrier Wharf, Gloucester GL99 9ZZ"),
    ("Unit 6, Carrowbeg Business Park, Falkirk FK99 9ZZ, Scotland", "Unit 6, Carrowbeg Business Park, Falkirk FK99 9ZZ"),
    ("Suite 210, 45 Harlan Avenue, Dayton, OH 45402", "Suite 210, 45 Harlan Avenue, Dayton, OH 45402"),
    ("260 Hollinby Lane, 6th Floor, New York, New York 10099", "260 Hollinby Lane, 6th Floor, New York, New York 10099"),
    ("Agent: Suite 4, Merrow Chambers, 18 Quillon Street, Bath BA99 9ZZ.",
     "Suite 4, Merrow Chambers, 18 Quillon Street, Bath BA99 9ZZ"),
    ("the owners of Rowan Cottage, 9 Mill Lane, Ludlow SY99 9ZZ, say",
     "Rowan Cottage, 9 Mill Lane, Ludlow SY99 9ZZ"),
    ("Flat 2, 14 Albion Street, Kendal", "Flat 2, 14 Albion Street, Kendal"),
])
def test_sub_building_and_building_parts_stay_inside_the_span(text, value):
    assert value in found(text)


def test_the_house_number_is_never_left_readable_beside_a_masked_town():
    out = masked("The Claimant, Ms Ola Bright, of Flat 7, 19 Marrowby Road, Hessleton, Leeds LS99 9ZZ, says this.")
    assert "Flat 7" not in out and "19" not in out and "Marrowby" not in out and "Hessleton" not in out
    out = masked("Office: 260 Hollinby Lane, 6th Floor, New York, NY 10099. Call us.")
    assert "6th" not in out and "260 Hollinby" not in out


# --- c. county, Eircode, DX, ZIP+4, PO box -------------------------------------------------------------------


@pytest.mark.parametrize("text,value", [
    ("11 Ashgrove Road, Drumquin, Co. Tyrone BT99 9ZZ, Northern Ireland",
     "11 Ashgrove Road, Drumquin, Co. Tyrone BT99 9ZZ"),
    ("4 Chapel Lane, Stanhope, County Durham DL99 9ZZ", "4 Chapel Lane, Stanhope, County Durham DL99 9ZZ"),
    ("Unit 5, Rathmore Industrial Park, Dublin 8, X99 TK4E", "Unit 5, Rathmore Industrial Park, Dublin 8, X99 TK4E"),
    ("4400 Kestrel Blvd NE, Albuquerque, NM 87110-1234", "4400 Kestrel Blvd NE, Albuquerque, NM 87110-1234"),
    ("PO Box 1234, Austin, TX 78701", "PO Box 1234, Austin, TX 78701"),
    ("P.O. Box 99", "P.O. Box 99"),
])
def test_county_eircode_zip4_and_po_box(text, value):
    assert value in found(text)


@pytest.mark.parametrize("text,value", [
    ("DX 12345 Exeter 2   |   Tel 01632 960123", "DX 12345 Exeter 2"),
    ("Document exchange: DX 4410 Tunbridge Wells.", "DX 4410 Tunbridge Wells"),
    ("By DX: DX 991 Kettlewick", "DX 991 Kettlewick"),
])
def test_dx_address(text, value):
    assert value in found(text)


def test_dx_stops_before_a_label_word():
    assert found("DX 12345 Exeter Tel 01632 960123") == ["DX 12345 Exeter"]
    assert found("the DX 12345 alone") == []


# --- e. legal text is never an address ------------------------------------------------------------------------


@pytest.mark.parametrize("text", [
    "In Hale v Corbin Ltd [2020] UKSC 9 the Supreme Court confirmed it.",
    "In Smith v Jones [2021] EWCA Civ 12 The Court of Appeal agreed.",
    "Under Schedule 2 Part 1 and Rule 12 Court fees apply.",
    "A Section 21 notice was served under Form 6A.",
    "See Chapter 7 Trustee duties and Article 8 Rights.",
    "The case went to 12 High Court judges in London.",
    "Clause 4 Payment Terms, London ZZ1 9ZZ, governs.",
    "In 2019 Tregwynt Holdings, Cardiff CF99 9ZZ, was formed.",
    "Paragraph 3 Green Belt policy applies.",
    "Exhibit 5 Park View letter was sent.",
])
def test_legal_text_is_not_an_address(text):
    vals = found(text)
    assert not any(("Court" in v or "Rule" in v or "Schedule" in v or "Section" in v or "Clause" in v
                    or "2019" in v or "Chapter" in v or "Paragraph" in v or "Exhibit" in v) for v in vals), vals


def test_court_names_and_firms_stay_outside_the_building_part():
    assert found("Bristol Crown Court, 1 Small Street, Bristol BS99 9ZZ") == ["1 Small Street, Bristol BS99 9ZZ"]
    assert found("Halbrook & Vane LLP, 6 Tidewell Street, Exeter EX99 9ZZ") == ["6 Tidewell Street, Exeter EX99 9ZZ"]
    assert found("Mr Ola Bright, 19 Marrowby Road, Leeds LS99 9ZZ") == ["19 Marrowby Road, Leeds LS99 9ZZ"]


def test_legal_paragraph_keeps_its_law_readable():
    text = ("In Hale v Corbin Ltd [2020] UKSC 9 the Supreme Court confirmed the test. Under Schedule 2 "
            "Part 1, Rule 12 and Section 21 of the Housing Act 1988, a Form 6A notice may be served.")
    out = masked(text)
    for keep in ("[2020] UKSC 9 the Supreme Court", "Schedule 2", "Part 1", "Rule 12", "Section 21",
                 "Housing Act 1988", "Form 6A"):
        assert keep in out, keep


# --- French text never meets the English rules ---------------------------------------------------------------


def test_the_new_detector_is_english_only():
    assert det._find_address_en_parts.langs == ("en",)
    assert det._find_address_en_parts in det.DETECTORS_EN


@pytest.mark.parametrize("text", [
    "Monsieur Paul Martin demeure 12 Clos des Lilas, 69000 Lyon, depuis 2019.",
    "La société a son siège au 3e étage, 8 rue de la Paix, 75002 Paris.",
    "Appartement 4, 27 avenue Victor Hugo, 13001 Marseille.",
    "Le Conseil d'État, statuant au contentieux, vu l'article 12 du code civil.",
])
def test_french_candidates_are_unchanged(text):
    rules = {c.detector for c in det.detect_candidates(text, lang="fr")}
    assert not rules & {"address_en_parts", "address_en_prefix", "address_en_head", "dx"}


def test_french_masking_is_the_same_with_and_without_the_english_rules(monkeypatch):
    text = ("Monsieur Paul Martin demeure Appartement 4, 12 Clos des Lilas, 69000 Lyon. Il a saisi la cour "
            "d'appel de Lyon le 3 mars 2024 au visa de l'article 1240 du code civil.")
    before = masked(text, language="fr", locale="fr")
    monkeypatch.setattr(det, "DETECTORS_EN", tuple(f for f in det.DETECTORS_EN if f is not det._find_address_en_parts))
    det._en_detectors.cache_clear()
    try:
        after = masked(text, language="fr", locale="fr")
    finally:
        det._en_detectors.cache_clear()
    assert before == after


# --- speed ---------------------------------------------------------------------------------------------------


def test_long_text_stays_fast():
    import time
    text = ("Ab, " * 40000) + "LS99 9ZZ " + ("Aa Bb Cc Dd " * 20000) + ("12 " * 50000)
    t0 = time.perf_counter()
    list(det._find_address_en_parts(text))
    assert time.perf_counter() - t0 < 2.0
    # a long run of spaces before a postcode (review D9: the part separator was quadratic on it)
    text = ("Ab" + " " * 200_000 + "LS99 9ZZ\n") * 2
    t0 = time.perf_counter()
    list(det._find_address_en_parts(text))
    list(det._EN_PART_SEP_RE.finditer(text))
    assert time.perf_counter() - t0 < 2.0
