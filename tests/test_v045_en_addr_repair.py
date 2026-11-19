"""v0.4.5 English address edges, repair after review (defects D1 to D10).

- D1: French output stays byte for byte as in 0.4.4. The English legal guard of the UK street path runs only in
  the English twin ``_find_address_en``.
- D2: a date ("12 March", "4 June") is never a house number and a street.
- D3: a number and capital words with no street word are a street only at the start of a part or after an address
  cue, never after a capitalised word ("Grade 2 Listed", "Model 3 Green").
- D4: street words that are also common nouns (USPS Publication 28 / Royal Mail PAF: Green, Rise, Villas,
  Cottages...) need a tail or an address cue.
- D5: a party or role word is never a town.
- D6: rural UK forms (Royal Mail PAF): a street with no house number, a house name with no building word, flats
  named by their floor, capitals, a postcode alone on its line, "DX:" and a Dublin postal district (An Post).
- D8: a DX address stands at the start of a line, after a comma, a bar, a colon or a postcode, or as "DX:".
- D9: no slow regular expression on long runs of spaces.

Every name, street, town and code is invented (UK postcodes in the unused ZZ inward range, Eircode routing key X99).
"""
from __future__ import annotations

import time

import pytest

from ragbase_shield.engine import Masker, MemoryStore
from ragbase_shield.engine import detectors as det


def masked(text: str, language: str = "en") -> str:
    m = Masker(MemoryStore(locale=language), locale=language, use_ner=False, language=language)
    return m.mask(text).text


# --- D1: French output is the 0.4.4 output ---------------------------------------------------------------------

# (input, the 0.4.4 output). These French sentences quote English citations, courts and legal units, so they reach
# the UK street path that French and English share.
FRENCH_044 = [
    ("Dans l'arrêt [2019] UKSC 41 The Supreme Court a tranché la question.",
     "Dans l'arrêt [2019] UKSC ADRESSE_1 a tranché la question."),
    ("Voir [2022] EWCA Civ 87 The Court of Appeal, cité par l'intimé.",
     "Voir [2022] EWCA Civ ADRESSE_1 of Appeal, cité par l'intimé."),
    ("Les 7 High Court judges ont rendu leur avis.", "Les ADRESSE_1 judges ont rendu leur avis."),
    ("Le témoin demeure 5 Family Court, Hull HU9 9ZZ.", "Le témoin demeure ADRESSE_1."),
    ("Selon la Form 8 Court Road notice, le délai court.", "Selon la Form ADRESSE_1 notice, le délai court."),
    ("La société est sise 22 County Court Road, Derby DE99 9ZZ.", "La société est sise ADRESSE_1."),
    ("Le Schedule 3 Court Fees Order est produit en pièce 2.",
     "Le Schedule 3 PERSONNE_A est produit en pièce 2."),
    ("Le 14 March Road accident a eu lieu à Leeds LS9 9ZZ.", "Le ADRESSE_1 accident a eu lieu à ADRESSE_2."),
    ("Monsieur Paul Tissier demeure Flat 4, 9 Corran Rise, Kendal LA9 9ZZ, depuis 2018.",
     "Monsieur PERSONNE_A demeure Flat 4, 9 Corran Rise, ADRESSE_1, depuis 2018."),
    ("La pièce 6 vise le DX 4410 Bristol 2 du cabinet.", "La pièce 6 vise le DX 4410 Bristol 2 du cabinet."),
]


@pytest.mark.parametrize("text,expected", FRENCH_044)
def test_french_output_is_the_044_output(text, expected):
    assert masked(text, language="fr") == expected


def test_the_english_guard_runs_only_for_english():
    assert det._find_address.langs == ("fr",)
    assert det._find_address_en.langs == ("en",)
    text = "Dans l'arrêt [2019] UKSC 41 The Supreme Court a tranché."
    fr = {(c.start, c.end) for c in det.detect_candidates(text, lang="fr") if c.kind == "ADDRESS"}
    assert fr  # the shared path is unchanged for French (0.4.4 reads "41 The Supreme Court" as a street)
    en = [c for c in det.detect_candidates(text, lang="en") if c.kind == "ADDRESS"]
    assert not en


def test_english_keeps_courts_and_citations_readable():
    out = masked("In Pell v Arden [2019] UKSC 41 The Supreme Court ruled, and 7 High Court judges agreed.")
    assert "[2019] UKSC 41 The Supreme Court" in out and "7 High Court judges" in out


# --- D2: dates ------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("text,keep", [
    ("Signed on 12 March, London EC9A 9ZZ.", "12 March"),
    ("Letter dated 4 June\nLeeds LS9 9ZZ", "4 June"),
    ("Agreed on 21 Sept, Hull HU9 9ZZ, by both parties.", "21 Sept"),
    ("The 4 July Parade permit was refused.", "4 July Parade"),
    ("Payment due 30 November, New York, NY 10099.", "30 November"),
])
def test_a_date_is_not_a_street(text, keep):
    assert keep in masked(text)


# --- D3: a number and capital words before a postcode -----------------------------------------------------------


@pytest.mark.parametrize("text,keep", [
    ("The meeting of the 5 Trustees, Hull HU9 9ZZ office, was held.", "5 Trustees"),
    ("The lease of 3 Retail Units, Kendal LA9 9ZZ is renewed.", "3 Retail Units"),
    ("The 14 Days Notice, Derby DE99 9ZZ was served.", "14 Days Notice"),
    ("The firm's 30 Employees, New York, NY 10099 are covered.", "30 Employees"),
    ("Of the 12 Claims, Austin, TX 78799 holds 4.", "12 Claims"),
    ("The barn is Grade 2 Listed, Kendal LA9 9ZZ keeps the records.", "Grade 2 Listed"),
    ("Model 7 Green, Austin, TX 78799 is the trim level.", "Model 7"),
    ("Room 6 Booking Form, Hull HU9 9ZZ.", "Room 6"),
    ("Tier 2 Sponsor Duties, Derby DE99 9ZZ, apply.", "Tier 2"),
])
def test_capital_words_after_a_number_are_not_a_street(text, keep):
    assert keep in masked(text)


def test_a_street_with_no_street_word_still_starts_a_part():
    out = masked("Office: 77 Saltmarsh Reach, Kendal LA9 9ZZ.")
    assert "Saltmarsh" not in out and "LA9 9ZZ" not in out
    out = masked("The tenant lives at 6 Corran Shute, Kendal LA9 9ZZ.")
    assert "Corran Shute" not in out


# --- D4: common-noun street words -------------------------------------------------------------------------------


@pytest.mark.parametrize("text,keep", [
    ("The fund issued 4 Climate Green Bonds in 2024.", "4 Climate Green Bonds"),
    ("The farm sale includes 5 Agricultural Buildings and a yard.", "5 Agricultural Buildings"),
    ("The estate has 3 Holiday Cottages let on licence.", "3 Holiday Cottages"),
    ("They built 6 Luxury Villas on the site.", "6 Luxury Villas"),
    ("Rents showed a 7 Percent Rise over the year.", "7 Percent Rise"),
    ("He scored 12 Dale points.", "12 Dale"),
])
def test_a_weak_street_word_needs_a_tail_or_a_cue(text, keep):
    assert keep in masked(text)


@pytest.mark.parametrize("text,gone", [
    ("The Claimant, of 9 Corran Rise, Kendal LA9 9ZZ, relies on CPR Part 36.", "9 Corran Rise"),
    ("She lives at 5 Tolley Green.", "5 Tolley Green"),
    ("Notices to 600 Harlan Crest, 14th Floor, Austin, TX 78799.", "600 Harlan Crest"),
])
def test_a_weak_street_word_with_a_tail_or_a_cue_is_masked(text, gone):
    out = masked(text)
    assert gone not in out and "Corran" not in out and "Tolley" not in out and "Harlan" not in out
    assert "CPR Part 36" in out or "Part 36" not in text


# --- D5: roles are never towns ----------------------------------------------------------------------------------


@pytest.mark.parametrize("text,keep", [
    ("Notice to the tenant at 14 Wrenfield Lane, Respondent.", "Respondent"),
    ("The keys stay at 3 Ottery Close, Landlord.", "Landlord"),
    ("Served at 8 Fernlow Road, Defendant.", "Defendant"),
])
def test_a_role_is_not_a_town(text, keep):
    out = masked(text)
    assert keep in out
    assert "Wrenfield" not in out and "Ottery" not in out and "Fernlow" not in out


# --- D6: rural and other common UK forms in one span ------------------------------------------------------------


@pytest.mark.parametrize("text,gone", [
    ("Rowan Cottage, Fen Lane, Ashcombe LA9 9ZZ", ["Rowan Cottage", "Fen Lane", "Ashcombe", "LA9 9ZZ"]),
    ("Highfield, Netherby Road, Ottery Wells EX99 9ZZ", ["Highfield", "Netherby Road", "Ottery", "EX99 9ZZ"]),
    ("The Old Vicarage, Church Lane, Little Hollinby, Norfolk NR99 9ZZ",
     ["Old Vicarage", "Church Lane", "Hollinby", "NR99 9ZZ"]),
    ("Correspondence address: The Larches, 4 Saltcote Lane, Kendal LA9 9ZZ.",
     ["The Larches", "4 Saltcote Lane", "Kendal", "LA9 9ZZ"]),
    ("Apartment 6, Seaward View, 3 Strand Walk, Bray, Co. Wicklow X99 K4D8",
     ["Apartment 6", "Seaward View", "3 Strand Walk", "Bray", "X99 K4D8"]),
    ("FLAT 2, 18 NETHERBY ROAD, KENDAL LA9 9ZZ", ["FLAT 2", "NETHERBY", "KENDAL", "LA9 9ZZ"]),
    ("PREMISES: UNIT 9, 40 SALTCOTE ROAD, DERBY DE99 9ZZ", ["UNIT 9", "SALTCOTE", "DERBY", "DE99 9ZZ"]),
    ("Basement Flat, 22 Hollinby Road, Kendal LA9 9ZZ", ["Basement", "22 Hollinby Road", "Kendal", "LA9 9ZZ"]),
    ("Garden Flat, 6 Ottery Mews, Bath BA9 9ZZ", ["Garden", "6 Ottery Mews", "BA9 9ZZ"]),
    ("Top Floor Flat, 3 Wrenfield Terrace, Bath BA9 9ZZ", ["Top Floor", "3 Wrenfield Terrace", "BA9 9ZZ"]),
    ("Our ref: KT/77\n\nThe Occupier\nThe Granary\nSaltcote Lane\nAshcombe\nLA9 9ZZ",
     ["The Granary", "Saltcote Lane", "Ashcombe", "LA9 9ZZ"]),
    ("Unit 4, Netherby Business Park, Dublin 15", ["Unit 4", "Netherby"]),
    ("DX: 77120 Kendal 2", ["77120", "Kendal 2"]),
])
def test_rural_and_block_forms_are_one_masked_span(text, gone):
    out = masked(text)
    for g in gone:
        assert g not in out, (g, out)


def test_the_occupier_line_and_the_reference_stay_readable():
    out = masked("Our ref: KT/77\n\nThe Occupier\nThe Granary\nSaltcote Lane\nAshcombe\nLA9 9ZZ")
    assert "The Occupier" in out


def test_one_rural_address_is_one_code():
    out = masked("Rowan Cottage, Fen Lane, Ashcombe LA9 9ZZ")
    assert out.count("ADDRESS_") == 1, out


def test_a_person_line_is_not_a_house_name():
    for text in ("Ms Ivy Tarn\n12 Netherby Road\nKendal LA9 9ZZ", "Ivy Tarn\n12 Netherby Road\nKendal LA9 9ZZ"):
        cands = det.detect_candidates(text, lang="en")
        spans = [c for c in det._select(c for c in cands if c.valid) if c.kind == "ADDRESS"]
        assert spans and all(text[c.start:c.end].startswith("12 Netherby Road") for c in spans), spans


@pytest.mark.parametrize("text,keep", [
    ("Item | Owner | Value | Source\nFMH, 12 Netherby Road, Kendal LA9 9ZZ | Joint | £400,000", "FMH"),
    ("The Supreme Court, Parliament Square, London SW9A 9ZZ, sits in Court 1.", "The Supreme Court"),
])
def test_a_person_a_defined_term_or_a_court_is_not_a_house_name(text, keep):
    assert keep in masked(text)


def test_a_postcode_is_never_masked_alone_on_an_ordinary_line():
    out = masked("Product code AB12 3CD is a test kit.")
    assert "AB12 3CD" in out


# --- D8: DX ------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("text,keep", [
    ("Sony DX 100 Camera specifications are listed.", "DX 100 Camera"),
    ("A DX 99 Pro scanner was bought.", "DX 99 Pro"),
    ("The new DX 7 Series printer arrived.", "DX 7 Series"),
])
def test_a_product_name_is_not_a_dx_address(text, keep):
    assert keep in masked(text)


@pytest.mark.parametrize("text,gone", [
    ("Halbrook LLP, 6 Tidewell Street, Exeter EX99 9ZZ, DX 4410 Exeter 2", "DX 4410"),
    ("DX 31877 Ashcombe\nTel 01632 960999", "DX 31877"),
    ("Exchange | DX 551 Kendal | open", "DX 551"),
])
def test_dx_addresses_in_their_usual_places(text, gone):
    assert gone not in masked(text)


# --- D9: speed ---------------------------------------------------------------------------------------------------


def test_part_separator_is_linear_on_long_space_runs():
    text = " " * 200_000
    t0 = time.perf_counter()
    list(det._EN_PART_SEP_RE.finditer(text))
    assert time.perf_counter() - t0 < 1.0


def test_english_detector_is_fast_on_hostile_text():
    for text in (("LS9 9ZZ" + " " * 293) * 600, ("NY 10099" + " " * 292) * 600, "12 Ab Cd Rise, " * 12000,
                 "DX 1 Ab " * 20000, " " * 150_000 + "Flat 4, 12 Mill Lane, Kendal LA9 9ZZ"):
        t0 = time.perf_counter()
        list(det._find_address_en_parts(text))
        list(det._find_address_us(text))
        assert time.perf_counter() - t0 < 3.0
