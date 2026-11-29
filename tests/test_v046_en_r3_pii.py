"""0.4.5 round 3 (lane "pii"): identifiers, post codes, street lines and person names of short English texts
(``engine/detectors_pii_en.py``, ``engine/en_short_names.py``, the title words of ``en_stopwords.txt``).

Every value and name here is invented: phones in the Ofcom drama ranges and the US 555 range, e-mail domains under
.example and .test, UK postcodes in the unused ZZ area and the unused KW99 district, US ZIP 99999, card numbers that start with 9 (no issuer) or
the published test numbers, names and streets made up for these tests. The French cases check that nothing of this
lane runs on a French text or in the last canary."""
from __future__ import annotations

import re

import pytest

from ragbase_shield.engine import Masker, MemoryStore
from ragbase_shield.engine import detectors as det
from ragbase_shield.engine import detectors_pii_en as pii
from ragbase_shield.engine import en_short_names as ens


def masked(text: str) -> str:
    return Masker(MemoryStore(locale="en"), locale="en", language="en", use_ner=False).mask(text).text


def assert_gone(value: str, out: str) -> None:
    """The value is gone and no piece of 3 or more characters of it is left."""
    assert value not in out, out
    for piece in re.split(r"[\s\-/.()#,]+", value):
        if len(piece) >= 3:
            assert piece not in out, (piece, out)


def assert_kept(words: str, out: str) -> None:
    assert words in out, out


def pii_finds(text: str) -> list[tuple[str, str]]:
    return [(c.detector, text[c.start:c.end]) for c in det.detect_candidates(text, lang="en")
            if c.detector.startswith("pii")]


# ---------------------------------------------------------------------------------------------- 1. digit chains

@pytest.mark.parametrize("text,value", [
    ("Call me on +44 20 7946 0958 after six.", "+44 20 7946 0958"),
    ("Reach us at 0044 20 7946 0123 or by e-mail.", "0044 20 7946 0123"),
    ("Her mobile is (555) 0123456 at all hours.", "(555) 0123456"),
    ("Office line 555.010.0199 is closed.", "555.010.0199"),
    ("The reference 9876 5432 1098 7654 is on the card.", "9876 5432 1098 7654"),
    ("Tax number 12345 67890 was given.", "12345 67890"),
    ("Her social number 9012345678 is on file.", "9012345678"),
    ("Voucher ID: 9100000000000017 for the hamper.", "9100000000000017"),
    ("A budget of $9234567890123456 was written on the card slip.", "9234567890123456"),
    ("Dial 001-555-010-0177 from abroad.", "001-555-010-0177"),
    ("Use 0190 - 1234 567 to reach the desk.", "0190 - 1234 567"),
])
def test_long_numbers_are_masked(text, value):
    assert_gone(value, masked(text))


@pytest.mark.parametrize("text,kept", [
    ("The fund holds $125000000 in cash.", "$125000000"),
    ("Revenue reached 1234567.50 last year.", "1234567.50"),
    ("Records for 1990 2000 2010 are archived.", "1990 2000 2010"),
    ("Steps 1 2 3 4 5 6 7 8 9 are listed.", "1 2 3 4 5 6 7 8 9"),
    ("The price is 12500 dollars.", "12500"),
    ("We expect 250000000 visitors.", "250000000"),
])
def test_amounts_years_and_counts_stay(text, kept):
    assert_kept(kept, masked(text))


def test_zip_plus_four_is_an_address():
    assert ("pii_zip4", "99999-1234") in pii_finds("Mail to Fairhollow 99999-1234 by Friday.")


# ---------------------------------------------------------------------------------------------- 2. codes

@pytest.mark.parametrize("text,value", [
    ("Present ID AB12345CD at the desk.", "AB12345CD"),
    ("Passport XK7714302 expires soon.", "XK7714302"),
    ("Licence Q4410837A is valid.", "Q4410837A"),
    ("Keep reference QZ99X81 safe.", "QZ99X81"),
    ("The licence QWERT.701015.J9.9AB was scanned.", "QWERT.701015.J9.9AB"),
    ("Licence QWERT 701015 J9 999 was checked.", "QWERT 701015 J9 999"),
    ("Licence QWERT - 701015 - J9 - 999 was copied.", "QWERT - 701015 - J9 - 999"),
])
def test_codes_are_masked(text, value):
    assert_gone(value, masked(text))


@pytest.mark.parametrize("code", ["250MG", "1080P", "COVID19", "SHA256", "WINDOWS10", "IHT400", "SH01",
                                  "32016R0679", "LCBKGB2B"])
def test_public_and_technical_codes_are_no_identifier(code):
    assert pii._code_ok(code) is False


@pytest.mark.parametrize("text,kept", [
    ("The spot OOH-SPOT-Q1-2025-01 runs in spring.", "OOH-SPOT-Q1-2025-01"),
    ("Part number QR41C55102 and TB09D77810 were shipped.", "QR41C55102"),
    ("Title: FY2026 Budget Review", "FY2026"),
    ("The exhibit is at folio AB4412 of the bundle.", "AB4412"),
    ("The product barcode EAN No. 5012345678900 is on the label.", "5012345678900"),
    ("Enter your PIN 1234 at the till.", "1234"),
    ("Her visa ending in 2027 allows her to remain.", "2027"),
])
def test_business_codes_and_public_numbers_stay(text, kept):
    assert_kept(kept, masked(text))


def test_hex_colour_stays():
    assert ("pii_code", "FF5733") not in pii_finds("The brand colour is #FF5733 on every page.")


def test_form_code_after_form_word_stays():
    assert not pii._code_ok("AB12CD34", "Fill in form AB12CD34 today.", 13)


def test_iban_label_is_not_part_of_a_code_chain():
    text = "Account 41208763 (IBAN GB99 ZZZZ 1234 5678 9012 34)."
    out = masked(text)
    assert "IBAN " in out and "34)" not in out, out
    assert not any(v.startswith("IBAN") for _d, v in pii_finds(text))


# ---------------------------------------------------------------------------------------------- 3. label words

@pytest.mark.parametrize("text,value", [
    ("Tax ID: 51207 for the form.", "51207"),
    ("Your card ending in 4417 was charged.", "4417"),
    ("Please call 555-0147 tonight.", "555-0147"),
    ("The ZIP code is 99999.", "99999"),
    ("Postal code: K9Z for the district.", "K9Z"),
    ("The postcode area ZZ99 is new.", "ZZ99"),
    ("National ID: X1234567A was shown.", "X1234567A"),
    ("Social security number: 987 65 4329 is reserved.", "987 65 4329"),
])
def test_values_after_label_words_are_masked(text, value):
    assert_gone(value, masked(text))


@pytest.mark.parametrize("text,value", [
    ("Bring your 51207733 driver's license to the desk.", "51207733"),
    ("Keep XK7714302 passport details safe.", "XK7714302"),
])
def test_value_before_its_label_word_is_masked(text, value):
    assert_gone(value, masked(text))


@pytest.mark.parametrize("text,value", [
    ("We moved to Dunbrook Vale (zip\u202f99999), and it is calm.", "99999"),
    ("- Postal code (ZIP): 99999", "99999"),
    ("Rents rose in the zip code zone 999999 last year.", "999999"),
    ("A postal code, such as 999999, will be listed.", "999999"),
])
def test_post_code_after_a_bracket_a_narrow_space_or_an_example_word(text, value):
    assert_gone(value, masked(text))


@pytest.mark.parametrize("text,value", [
    ("Rents rose in the zip\u2011code area ZZ99, and stayed high.", "ZZ99"),
    ("Prices in the postal region 999999 fell.", "999999"),
    ("The office moved to Quillnagar – 999999 last year.", "999999"),
    ("She grew up in Dunbrook (K9Z) and moved.", "K9Z"),
    ("Her flat is in Leeds (ZZ99) near the park.", "ZZ99"),
])
def test_post_codes_after_a_town_or_a_zone_label(text, value):
    assert_gone(value, masked(text))


@pytest.mark.parametrize("text,kept", [
    ("The Invoice – 123456 was paid.", "123456"),
    ("The model Series (A1B) is new.", "A1B"),
    ("Version (V2X) shipped.", "V2X"),
    ("London (2019) was a good year.", "2019"),
    ("Malik Quillfern (IC3) joins the pod as Coordinator.", "IC3"),
])
def test_codes_after_words_that_name_no_town_stay(text, kept):
    assert_kept(kept, masked(text))


def test_narrow_no_break_space_is_a_space_of_a_street_line():
    out = masked("She lives at 12\u202fQuillfern Road, Dunbrook, and walks.")
    assert "Quillfern" not in out and "Dunbrook" not in out, out


@pytest.mark.parametrize("text,value", [
    ("Please send your national id number (QWERTYUIOP) and the form.", "QWERTYUIOP"),
    ("Please submit your id card QWERTYUIOP by Friday.", "QWERTYUIOP"),
    ("Bring your driver's license – QWERTYUIOP; and your badge.", "QWERTYUIOP"),
    ("Passport no.: ZXCVBNMLKJ was checked.", "ZXCVBNMLKJ"),
])
def test_code_of_capital_letters_after_a_document_word_is_masked(text, value):
    assert_gone(value, masked(text))


@pytest.mark.parametrize("text,kept", [
    ("Bring your ID card (REQUIRED) and a pen.", "REQUIRED"),
    ("Her driver's license SUSPENDED notice came today.", "SUSPENDED"),
    ("Passport: NONE on file.", "NONE"),
])
def test_word_in_capitals_after_a_document_word_stays(text, kept):
    assert_kept(kept, masked(text))


def test_long_number_in_card_groups_is_masked_with_no_luhn_check():
    """9999 0000 1111 2229 fails the Luhn check; a number in card groups is masked all the same."""
    assert_gone("9999 0000 1111 2229", masked("My Visa is 9999 0000 1111 2229, expiry next year."))


def test_zip_code_after_its_label_is_masked():
    """Behaviour change of round 3: 0.4.4 left a ZIP code alone readable (tests/test_v02_en.py guard list); a ZIP
    code after its label word is a post code of a person's address and is masked now."""
    assert ("pii_zip", "62704") in pii_finds("zip 62704 alone")
    assert_gone("62704", masked("Her zip 62704 is on the form."))


def test_label_word_needs_a_value_shape():
    out = masked("The licence fee of 500 is due in 2026.")
    assert_kept("licence fee of 500", out)
    assert_kept("2026", out)


def test_identifier_label_words_are_no_company():
    out = masked("Please quote your Social Insurance Number and your Health Insurance Number.")
    assert_kept("Social Insurance Number", out)
    assert_kept("Health Insurance Number", out)


# ---------------------------------------------------------------------------------------------- 4. post codes

@pytest.mark.parametrize("text,value", [
    ("Send it to KW99 9ZZ please.", "KW99 9ZZ"),
    ("The code K9Z 9Z9 is on the parcel.", "K9Z 9Z9"),
])
def test_full_post_codes_alone_are_masked(text, value):
    assert_gone(value, masked(text))


# ---------------------------------------------------------------------------------------------- 5. street lines

@pytest.mark.parametrize("text,value", [
    ("Send the papers to our office at 4821 Quillfern Road, Dunbrook 99999.", "4821 Quillfern Road, Dunbrook 99999"),
    ("The workshop is at Larkspur Lane #742, Fairhollow.", "Larkspur Lane #742, Fairhollow"),
    ("Residential address: 77 Thistlecombe Drive, Quarrendon, ZZ9 9ZZ.", "77 Thistlecombe Drive, Quarrendon, ZZ9 9ZZ"),
    ("The venue is at Range Road 274 in Fairhollow.", "Range Road 274"),
    ("Our office: Larkspur Avenue 274, Fairhollow, Ontario.", "Larkspur Avenue 274, Fairhollow, Ontario"),
    ("Venue: 88 Rue Sainte-Quillfern, Brackenmoor, K9Z 9Z9.", "88 Rue Sainte-Quillfern, Brackenmoor, K9Z 9Z9"),
    ("Meet me on Quillfern Road near the gate.", "Quillfern Road"),
    ("Deliver to Kettlewick Drive 12, Brackenmoor.", "Kettlewick Drive 12, Brackenmoor"),
])
def test_street_lines_are_masked(text, value):
    assert_gone(value, masked(text))


def test_second_locality_must_be_a_region():
    out = masked("He lives at 9 Ferry Road, Leeds, Morley Estates, the landlord.")
    assert "Morley Estates" in out and "Ferry" not in out, out


def test_street_number_word_stays_readable():
    out = masked("Visit us at Kettlewick Street No. 58, Brackenmoor.")
    assert "No." in out and "Kettlewick" not in out and "58" not in out, out


def test_building_and_street_fields():
    out = masked("Building No.: 4417 • Street: Pennyfeather Marg • City: Quillnagar")
    assert "4417" not in out and "Pennyfeather Marg" not in out and "Building No.:" in out, out


def test_building_number_after_its_word():
    out = masked("Meet me near building number 12 at noon.")
    assert "12" not in out and "building number" in out, out


def test_unit_word_alone_is_no_address():
    assert_kept("Suite 6C", masked("The Infusion Suite 6C opens on Monday."))


def test_address_field_keeps_the_post_code_label():
    out = masked("Address: 12 Quillfern Road, Dunbrook - ZIP 99999")
    assert "ZIP" in out and "Quillfern" not in out and "99999" not in out, out


def test_email_address_field_is_no_postal_address():
    assert not any(d == "pii_field_address" for d, _v in pii_finds("E-mail address: z99@example.test (work)"))


def test_town_after_a_space_and_a_comma_joins_the_street_line():
    out = masked("They live at 4821 Quillfern Road , Dunbrook , and work nearby.")
    assert "Quillfern" not in out and "Dunbrook" not in out, out


# ---------------------------------------------------------------------------------------------- 5b. continental lines

@pytest.mark.parametrize("text,value", [
    ("The registered office is at Quillfernintie 4, 99999 Dunvaara, Finland, and it trades.",
     "Quillfernintie 4, 99999 Dunvaara, Finland"),
    ("office at Quillfernintie 4 , 99999 Dunvaara , Finland , which", "Quillfernintie 4 , 99999 Dunvaara , Finland"),
    ("seat at ul . Quillfernska 12 , 99 - 999 Dunbrovo , Poland .", "ul . Quillfernska 12 , 99 - 999 Dunbrovo , Poland"),
    ("established at 12 , rue des Quillferns , L - 9999 Dunbourg ( Luxembourg ) , in",
     "12 , rue des Quillferns , L - 9999 Dunbourg ( Luxembourg )"),
    ("Kaverion Ltd , Unit 9 , Quillfern Business Park , Dublin 24 , Ireland , the applicant",
     "Unit 9 , Quillfern Business Park , Dublin 24 , Ireland"),
    ("Zarvenka SA , avenue Quillfern 9 , 9999 Dunbrook , Belgium , represented",
     "avenue Quillfern 9 , 9999 Dunbrook , Belgium"),
    ("office at Quillfernská 1511 / 230 , 999 99 Dunbrava , Czechia .", "Quillfernská 1511 / 230 , 999 99 Dunbrava , Czechia"),
    ("at 12 Quillfern Square , Dublin 2 , Ireland , and", "12 Quillfern Square , Dublin 2 , Ireland"),
    ("office at 9 quai Quill - Fern , 9999 Dunbourg ( Luxembourg ) , in", "9 quai Quill - Fern , 9999 Dunbourg ( Luxembourg )"),
    ("Write to:\nQuillfernstraße 12\n99999 Dunburg\nGermany", "Quillfernstraße 12\n99999 Dunburg\nGermany"),
])
def test_continental_street_lines_are_one_address(text, value):
    assert ("pii_eu_line", value) in pii_finds(text)
    assert_gone(value, masked(text))


def test_post_code_and_town_after_a_company_are_an_address():
    assert ("pii_eu_line", "99999 Dunvaara, Finland") in pii_finds("Lumivaara Oyj, 99999 Dunvaara, Finland")


def test_region_before_the_country_joins_the_line():
    text = "office at Quillfern Road 9 , 99999 Dunvaara , Brackenmoor County , Ireland , the"
    assert ("pii_eu_line", "Quillfern Road 9 , 99999 Dunvaara , Brackenmoor County , Ireland") in pii_finds(text)


@pytest.mark.parametrize("text", [
    "Article 4, 2019 Commission decided.",
    "Phase 2, 12345 Quillfern shares were sold.",
    "On June 4, 2019 Kaverion Thistlewood signed.",
    "Suite 4, 1200 Quillfern Road, Dunbrook",
    "Items 4, 1250 Units, 2000 Boxes",
    "see points 12, 2015 Guidelines",
    "Kaverion has 10,000, 15000 Quillfern votes",
    "In Dunvaara 4 people came, Dublin 4 people stayed.",
    "Ship the order, SB-2604 Quillfern Linen, by Friday.",
])
def test_numbers_before_a_comma_are_no_continental_line(text):
    assert not [v for d, v in pii_finds(text) if d == "pii_eu_line"], pii_finds(text)


# ---------------------------------------------------------------------------------------------- 5c. public numbers

@pytest.mark.parametrize("text,kept", [
    ("goods of TARIC codes 9999 70 10 15 and 9999 70 10 50 , from", "9999 70 10 15"),
    ("the mark registered on 9 January 2015 under No 012 345 678 for olive oil", "012 345 678"),
    ("( OJ S 186/2023 , notice No 999999-9999 ) , the Commission", "999999-9999"),
    ("dihydroxypropyl dodecanoate , C17H26O4 , CAS No 999-99-9", "C17H26O4"),
    ("Directive 2006/126/EC on driving licences ( OJ L 403 , 30.12.2006 , p. 18 )", "OJ L 403"),
])
def test_customs_register_and_journal_numbers_stay(text, kept):
    assert_kept(kept, masked(text))


# ---------------------------------------------------------------------------------------------- 6. names

@pytest.mark.parametrize("text,name", [
    ("Dear Zarvenka Quillfeather,\nThank you for your order.", "Zarvenka Quillfeather"),
    ("Hello Kaverion, could you confirm the room?", "Kaverion"),
    ("Dear Mayoress Quellwater, thank you.", "Quellwater"),
    ("Dear Mstr Pennyfeather, welcome back.", "Pennyfeather"),
    ("Best regards,\nZarvenka Quillfeather\nSenior Analyst", "Zarvenka Quillfeather"),
    ("Please send it by Friday. Thanks, Ottrella", "Ottrella"),
    ("Collector: Zarvenka Quillfeather | DOB: 1980-12-02", "Zarvenka Quillfeather"),
    ("Full name: Zarvenka Quillfeather; Email: zq@example.test", "Zarvenka Quillfeather"),
    ("The study is led by Kaverion Thistlewood and his team.", "Kaverion Thistlewood"),
    ("Kaverion wrote: 'I reviewed my notes.'", "Kaverion"),
    ("Kaverion: 'Is the lab open?' Ottrella: 'It is.'", "Ottrella"),
    ("I, Kaverion Thistlewood, agree to the terms.", "Kaverion Thistlewood"),
    ("My name is Zarvenka Quillfeather and I live here.", "Zarvenka Quillfeather"),
    ("Contact zarvenka.quillfeather@example.test or Zarvenka Quillfeather directly.", "Zarvenka Quillfeather"),
    ("Report by Zarvenka Quillfeather (email: zq@example.test).", "Zarvenka Quillfeather"),
    ("The analyst, Kaverion Thistlewood, reviewed the file.", "Kaverion Thistlewood"),
    ("Dear Venere Rill, please sign the form.", "Venere Rill"),
    ("Kaverion @ 10:32: the files are ready for review", "Kaverion"),
    ("Full name: Zarvenka Ottrella Kaverion Quillfeather Thistlewood\nAge: 41", "Zarvenka Ottrella Kaverion "
                                                                               "Quillfeather Thistlewood"),
])
def test_names_of_short_texts_are_masked(text, name):
    out = masked(text)
    for w in name.split():
        assert w not in out, (w, out)


@pytest.mark.parametrize("text,name", [
    ("Notes from the call. Kaverion @ 10:32: the files are ready for review.", "Kaverion"),
    ("11/02/2026 Kaverion Thistlewood (10:32 AM): I sent the draft to the team.", "Kaverion Thistlewood"),
    ("2nd March 2026 Kaverion Thistlewood: \"I sent the draft.\"", "Kaverion Thistlewood"),
    ("2026-03-02T10:32:00 Ottrella Pennyfeather: \"Thanks for the update.\"", "Ottrella Pennyfeather"),
])
def test_speakers_of_chat_exports_after_a_date_or_a_time(text, name):
    assert ("short_speaker", name) in [(r, text[s:e]) for s, e, r in ens.short_text_names(text)]


@pytest.mark.parametrize("text", [
    "11/02/2026 Standup (10:00 AM): we discussed the plan for the week.",
    "11/02/2026 Budget Review: we discussed the plan for the week.",
    "At 10:32 Meeting: agenda items were shared with the board.",
    "12/03/2026 Kaverion Holdings: revenue rose by ten per cent.",
])
def test_headings_after_a_date_are_no_speakers(text):
    assert not ens.short_text_names(text), ens.short_text_names(text)


def test_email_name_is_one_code():
    out = masked("Contact zarvenka.quillfeather@example.test or Zarvenka Quillfeather directly.")
    assert re.search(r"or PERSON_[A-Z]+ directly", out), out


@pytest.mark.parametrize("text,kept", [
    ("Write to field.ops@example.test about the Field Ops rota.", "Field Ops"),
    ("Escalation: we page the on-call lead first.", "Escalation"),
    ("The depot in San Jose ships to Long Beach.", "San Jose"),
    ("Dear Customer, your parcel is ready.", "Dear Customer"),
    ("Hi Team, the build is green.", "Hi Team"),
    ("Dear Hiring Manager, please find my letter.", "Dear Hiring Manager"),
    ("Age: 34\nSex: F\nZip: 99999", "Sex: F"),
    ("We keep the Toyota Hilux in the yard.", "Toyota Hilux"),
    ("The Packing Checklist is attached.", "Packing Checklist"),
    ("Yours faithfully,\nBrackwater & Thorne LLP", "Yours faithfully"),
    ("Best regards,\nThe Collaboration Hub", "The Collaboration Hub"),
])
def test_words_that_are_no_names_stay(text, kept):
    assert_kept(kept, masked(text))


def test_possessive_ends_a_name_pair():
    spans = ens.short_text_names("The Larchmont Vale's Head of Data signed it.")
    assert all("Head" not in "The Larchmont Vale's Head of Data signed it."[s:e] for s, e, _r in spans)


def test_name_pair_never_crosses_a_table_column():
    text = "Owner: Lowry                       Drumquill Farm; 07700 900526"
    assert not any(r == "short_pair" and "Drumquill" in text[s:e] and "Lowry" in text[s:e]
                   for s, e, r in ens.short_text_names(text))


@pytest.mark.parametrize("text", [
    "the Comune di Dunbrova and the Dyrektor Izby Administracji Skarbowej w Dunbrovie",
    "published in the Belgisch Staatsblad of 4 May",
    "before the Juzgado de Primera Instancia of Dunbrova",
])
def test_public_bodies_of_europe_are_no_name_pair(text):
    assert not any(r == "short_pair" for _s, _e, r in ens.short_text_names(text))


@pytest.mark.parametrize("text", [
    "the Supreme Military Court (Quillvark Dunbrevi Mahkemesi) held",
    "the Prosecutor's Office (Quillvarka Dunbrevska) said",
    "the Regional Governor (Quillvarka Dunbrevska) decided",
    "born in the village of Ayios Quillvarkos near the coast",
])
def test_body_names_in_brackets_and_saint_places_are_no_name_pair(text):
    assert not any(r == "short_pair" for _s, _e, r in ens.short_text_names(text)), ens.short_text_names(text)


def test_pair_needs_one_word_that_is_no_english_word():
    assert not any(r == "short_pair" for _s, _e, r in ens.short_text_names("We met Rose Brown at the fair."))


def test_name_like_refuses_words():
    for w in ("Customer", "Team", "Sex", "Monday", "Street", "Ltd", "Madam"):
        assert ens.name_like(w) is False, w
    for w in ("Zarvenka", "Quillfeather", "Kaverion", "Priya"):
        assert ens.name_like(w) is True, w


# ---------------------------------------------------------------------------------------------- 7. French

FRENCH = ("Madame Zarvenka Quillfeather, demeurant 12 rue des Lilas, téléphone 06 12 34 56 78, a remis la pièce "
          "XK7714302. Bien cordialement,\nKaverion Thistlewood")


def test_french_text_runs_no_detector_of_this_lane():
    assert not [c for c in det.detect_candidates(FRENCH, lang="fr") if c.detector.startswith("pii")]


def test_last_canary_runs_no_detector_of_this_lane():
    assert not [c for c in det.detect_candidates(FRENCH + " 9876 5432 1098 7654") if c.detector.startswith("pii")]


def test_every_detector_of_this_lane_is_english_only_and_out_of_the_canary():
    for f in pii.DETECTORS_PII_EN:
        assert getattr(f, "langs", None) == ("en",)
        assert getattr(f, "canary", True) is False


def test_french_masker_output_does_not_call_the_short_name_rules(monkeypatch):
    calls = []
    real = ens.short_text_names
    monkeypatch.setattr(ens, "short_text_names", lambda t: calls.append(t) or real(t))
    Masker(MemoryStore(locale="fr"), locale="fr", language="fr", use_ner=False).mask(FRENCH)
    assert calls == []
