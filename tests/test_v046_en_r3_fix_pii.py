"""0.4.6, fixes of the round 3 review, group "pii" part A (``engine/en_short_names.py``,
``engine/detectors_pii_en.py``, the title words of ``en_stopwords.txt``): items P01, P02, P03, P05, P08, P09, P10,
P12, P20 and P31 of HUB_REVIEW_TRIAGE.md.

Every value and name here is invented: names, firms, streets and towns made up for these tests, UK postcodes in
the unused ZZ area, US ZIP 99999, Australian post code 9999, Eircode routing key X99 (none exists), e-mail domains
under .example and .test, phones in the Ofcom drama range. "AB 123456 C" is the form of the example number of the
public guidance on National Insurance numbers."""
from __future__ import annotations

import re
import time

import pytest

from ragbase_shield.engine import Masker, MemoryStore
from ragbase_shield.engine import detectors as det
from ragbase_shield.engine import detectors_pii_en as pii
from ragbase_shield.engine import en_short_names as ens
from ragbase_shield.engine import locale as lc

PROSE = ("The parties met in the spring to discuss the supply of goods and the terms of payment for the year. "
         * 16)


def masked(text: str) -> str:
    return Masker(MemoryStore(locale="en"), locale="en", language="en", use_ner=False).mask(text).text


def names(text: str) -> list[tuple[str, str]]:
    return [(r, text[s:e]) for s, e, r in ens.short_text_names(text)]


def pii_finds(text: str) -> list[tuple[str, str]]:
    return [(c.detector, text[c.start:c.end]) for c in det.detect_candidates(text, lang="en")
            if c.detector.startswith("pii")]


def assert_gone(value: str, out: str) -> None:
    assert value not in out, out
    for piece in re.split(r"[\s\-/.()#,]+", value):
        if len(piece) >= 3:
            assert piece not in out, (piece, out)


# ------------------------------------------------------------------------------------------------ P01 word lists

def test_no_list_of_brands_or_technical_tokens_is_left():
    assert not hasattr(ens, "_BRANDS")
    assert not hasattr(pii, "_TECH_CODES")


@pytest.mark.parametrize("word", ["Trello", "Zendesk", "Confluence", "Asana"])
def test_a_public_tool_of_the_bundle_is_no_name_word_of_a_pair(word):
    assert ens._coined(word) is True
    assert not names("Please log the task in " + word + " Zarvo today.")


@pytest.mark.parametrize("word", ["McDunmore", "MacQuillan", "DeZarven", "FitzQuillan", "Zarvenka", "QuillSync",
                                  "ZARVOnet"])
def test_the_way_a_word_is_written_is_no_trade_name_signal(word):
    # a surname with a prefix, and a product name of a private company: both stay name words (and stay masked)
    assert ens._coined(word) is False
    assert ens.name_like(word) is True


@pytest.mark.parametrize("text", [
    "Our bank is Dunvarro Quellmark Commercial Banking. Commercial terms apply.",
    "The landlord is Dunvarro Quellmark Properties and the rent is due.",
    "We wrote to Dunvarro Quellmark Motors about the van.",
])
def test_pair_before_a_company_word_of_the_bundle_is_no_person(text):
    assert not any(r == "short_pair" for r, _v in names(text)), names(text)


def test_product_name_of_a_private_company_and_a_name_pair_are_masked():
    for pair in ("QuillSync Zarvo", "Ottrella McDunmore", "ZARVOnet Quellmark"):
        text = "Our team met " + pair + " about the new plan."
        assert ("short_pair", pair) in names(text), names(text)
        out = masked(text)
        assert pair.split()[0] not in out and pair.split()[1] not in out, out


@pytest.mark.parametrize("local", ["field.ops", "price-desk", "quick.intake", "info", "kestrel.team",
                                   "no-reply"])
def test_a_local_part_of_english_words_is_a_shared_mailbox(local):
    assert ens._shared_local(local) is True


@pytest.mark.parametrize("local", ["zarvenka.baker", "k.thistlewood", "zarvenkaq", "kaverion", "priya.field"])
def test_a_local_part_with_a_name_is_a_personal_mailbox(local):
    assert ens._shared_local(local) is False


def test_role_list_holds_only_mailbox_words():
    for word in ("pilot", "quick", "intake", "price", "pricing", "field", "escalation"):
        assert word not in ens._ROLE_LOCALS, word


def test_shared_mailbox_names_no_person_and_a_personal_one_does():
    assert not names("Write to kestrel.pilot@example.test and Kestrel will answer the same day.")
    out = masked("Write to zarvenka.baker@example.test or ask Zarvenka about the rota of next week.")
    assert "Zarvenka" not in out, out


def test_public_body_list_holds_base_nouns_only():
    for word in ("izbie", "izby", "dyrektora", "skarbowej", "administracji", "okregowy", "urzedu"):
        assert not ens._public_body_word(word.capitalize()), word
    for word in ("Comune", "Ministerio", "Finanzamt", "Dyrektor", "Gemeente"):
        assert ens._public_body_word(word), word
    assert not any(r == "short_pair" for r, _v in names("an appeal to the Dyrektor Dunbrovski w Dunbrovie was made"))


# ------------------------------------------------------------------------------------------------ P02 titles

NEW_TITLES = ("mayoress", "mstr", "cllr", "councillor", "magistrate", "notary", "premier", "minister", "prefect",
              "viscount", "viscountess", "baroness", "countess", "duchess", "marchioness", "sheikh", "shri", "smt")


def test_round3_title_words_are_titles_and_no_general_stop_words():
    b = lc.bundle("en")
    for word in NEW_TITLES:
        assert word in b.titles, word
        assert word not in b.stopwords, word


def test_every_title_of_the_bundle_is_read_before_a_name():
    for word in lc.bundle("en").titles:
        if word.isalpha():
            assert ens._title_re().match(word.capitalize() + " Quillfern"), word


@pytest.mark.parametrize("text,name", [
    ("Dear Baroness Quillfern,\nThank you for your letter.", "Quillfern"),
    ("Hello Sheikh Zarvenka, the report is ready.", "Zarvenka"),
    ("Dear Viscount Thistlewood, welcome back.", "Thistlewood"),
    ("Dear Minister Quillfeather, thank you.", "Quillfeather"),
    ("Dear Rabbi Dunmore, thank you for the kind words.", "Dunmore"),
    ("Yours sincerely,\nMagistrate Kaverion Thistlewood", "Kaverion Thistlewood"),
])
def test_name_after_a_title_of_the_list_in_a_greeting_or_a_sign_off(text, name):
    assert name in [v for r, v in names(text) if r in ("short_greeting", "short_signoff")], names(text)
    out = masked(text)
    for w in name.split():
        assert w not in out, out


@pytest.mark.parametrize("text", [
    "Dear General Manager, please find the report.",
    "Dear Private Client Team, the files are ready.",
    "Hello Major Accounts, the rota is ready.",
])
def test_title_word_before_a_role_names_no_person(text):
    assert not names(text), names(text)


@pytest.mark.parametrize("text,company", [
    ("We met the team of Premier Tarvish Foods Ltd last week in the new office.", "Premier Tarvish Foods"),
    ("The claim was filed against Minister Quillfern Group plc before the court.", "Minister Quillfern Group"),
    ("The lender is Prefect Zarvenka Capital Inc. and the loan is repaid.", "Prefect Zarvenka Capital"),
])
def test_company_that_starts_with_a_title_word_is_masked_whole(text, company):
    out = masked(text)
    for w in company.split():
        assert w not in out, out


# ------------------------------------------------------------------------------------------------ P03 name pairs

def test_pair_alone_in_long_prose_is_no_person():
    text = PROSE + "The report cites Dunvarro Quellmark in a note. " + PROSE
    assert len(text) > ens._SHORT_TEXT
    assert not any(r == "short_pair" for r, _v in names(text)), names(text)


@pytest.mark.parametrize("middle", [
    "The witness Dunvarro Quellmark gave evidence. " + PROSE + "Later Quellmark left the room. ",  # a repeat
    "She spoke with Priya Quellmark about the file. ",                                            # a first name
    "\nDunvarro Quellmark\n",                                                                     # a line of a form
    "\nWitness list: Dunvarro Quellmark and the two clerks of the court were heard on that day.\n",  # a field mark
    "The fee note lists the sessions of the month (Dunvarro Quellmark, 8 sessions) and the travel costs. ",  # a bracket
    "\nTreatment of the month ....... EUR 520.00 with Dunvarro Quellmark for the eight sessions of March\n",  # a schedule
])
def test_pair_with_a_second_signal_in_long_prose_is_a_person(middle):
    text = PROSE + middle + PROSE
    assert any(r == "short_pair" and v.endswith("Quellmark") for r, v in names(text)), names(text)


def test_pair_in_a_list_of_names_takes_the_signal_of_its_neighbour():
    middle = "The court sat as Priya Quellmark, Dunvarro Thistlewood, Varnock Ellerquist and Ottrella Zarven, judges. "
    text = PROSE + middle + PROSE
    got = [v for r, v in names(text) if r == "short_pair"]
    assert got == ["Priya Quellmark", "Dunvarro Thistlewood", "Varnock Ellerquist", "Ottrella Zarven"], got
    skipped = PROSE + "The court sat as Priya Quellmark, Rose Brown and Dunvarro Thistlewood, judges. " + PROSE
    assert [v for r, v in names(skipped) if r == "short_pair"] == ["Priya Quellmark", "Dunvarro Thistlewood"]
    alone = PROSE + "The court cited Dunvarro Thistlewood, Varnock Ellerquist and others. " + PROSE
    assert not [v for r, v in names(alone) if r == "short_pair"]


def test_pair_in_a_short_text_is_a_person_and_is_masked():
    text = "The analyst, Dunvarro Quellmark, reviewed the file."
    assert ("short_pair", "Dunvarro Quellmark") in names(text)
    assert_gone("Dunvarro Quellmark", masked(text))


def test_repeated_pair_in_long_prose_is_masked():
    text = PROSE + "The witness Dunvarro Quellmark gave evidence. " + PROSE + "Later Quellmark left the room. "
    out = masked(text)
    assert "Dunvarro" not in out and "Quellmark" not in out


# ------------------------------------------------------------------------------------------------ P05 codes

@pytest.mark.parametrize("code", ["ISO27001", "IEC62304", "IEEE80211", "HTTP1234", "WINDOWS10", "AGENDA2030"])
def test_standard_and_word_or_acronym_with_a_number_are_no_identifier(code):
    assert pii._code_ok(code) is False


@pytest.mark.parametrize("code", ["XK7714302", "QZRT7714", "PIN12345", "SSN12345", "QXV27001"])
def test_code_and_number_after_an_identifier_acronym_are_identifiers(code):
    assert pii._code_ok(code) is True


def test_hashtag_stays_and_a_code_after_a_hash_is_masked():
    text = "Tags: #EXPO2030 #QXVT256 and the code #QX7714302"
    assert pii_finds(text) == [("pii_code", "QX7714302")]
    out = masked(text)
    assert "#EXPO2030" in out and "#QXVT256" in out and "QX7714302" not in out, out


def test_trade_names_are_no_cue_words_of_a_public_code():
    assert "zoom" not in pii._PRODUCT_CUE_RE.pattern and "teams" not in pii._PRODUCT_CUE_RE.pattern
    assert pii._product_before("Meeting ID 482 211 0937", 11)


# ------------------------------------------------------------------------------------------------ P08 post codes

@pytest.mark.parametrize("text,value,rule", [
    ("Her Eircode is X99 F4E2 and that is all.", "X99 F4E2", "pii_zip"),
    ("She lives in Dunvale NSW 9999 now.", "9999", "pii_postcode_au"),
    ("The depot is in Dunvale, WA 9999 this year.", "9999", "pii_postcode_au"),
    ("The office is in VIC 9999 this year.", "9999", "pii_postcode_au"),
    ("Write to PO Box 12, Dunbrook ZZ9 9ZZ for the forms.", "PO Box 12, Dunbrook ZZ9 9ZZ", "pii_po_box"),
    ("Write to P.O. Box 4417, Dunbrook, OH 99999 for the forms.", "P.O. Box 4417, Dunbrook, OH 99999", "pii_po_box"),
    ("Write to GPO Box 12 for the forms.", "GPO Box 12", "pii_po_box"),
    ("Write to Locked Bag 7, Dunvale NSW 9999 for the forms.", "Locked Bag 7, Dunvale NSW 9999", "pii_po_box"),
    ("Send it to 12 Quillfern Road, Dunvale NSW 9999 today.", "12 Quillfern Road, Dunvale NSW 9999", "pii_street"),
    ("Send it to 12 Quillfern Road, Dunbrook, X99 F4E2 today.", "12 Quillfern Road, Dunbrook, X99 F4E2", "pii_street"),
    ("Eircode: X99 9999", "X99 9999", "pii_zip"),
])
def test_irish_and_australian_codes_and_po_boxes_are_addresses(text, value, rule):
    assert (rule, value) in pii_finds(text), pii_finds(text)
    out = masked(text)
    assert value not in out, out


@pytest.mark.parametrize("text", [
    "THE EQUALITY ACT 2010 applies here.",
    "The Housing Act 1988 applies here.",
    "Lot X99 9999 was sold.",
    "The parts were a gasket X99 F4E2 and a valve X99 K2P4.",
    "Tick the box 12 on the form.",
    "The Ballot Box 12 was sealed.",
])
def test_statutes_lots_and_boxes_are_no_post_code(text):
    assert not [f for f in pii_finds(text) if f[0] in ("pii_postcode_au", "pii_zip", "pii_po_box")]


# ------------------------------------------------------------------------------------------------ P09 name forms

@pytest.mark.parametrize("text,found", [
    ("NAME: KAVERION THISTLEWOOD\nAGE: 41", ["KAVERION THISTLEWOOD"]),
    ("Yours sincerely,\nKAVERION THISTLEWOOD\nDirector", ["KAVERION THISTLEWOOD"]),
    ("I, KAVERION THISTLEWOOD, agree to the terms.", ["KAVERION THISTLEWOOD"]),
    ("Name: K. Thistlewood\nAge: 41", ["K. Thistlewood"]),
    ("To: R. J. Dunmore\nSubject: rota", ["R. J. Dunmore"]),
    ("Signed by: Kaverion J. Thistlewood, Director", ["Kaverion J. Thistlewood"]),
    ("Dear Kaverion F Thistlewood, welcome.", ["Kaverion F Thistlewood"]),
    ("Name: Thistlewood, Kaverion\nDOB: 1980-12-02", ["Thistlewood", "Kaverion"]),
    ("PATIENT: THISTLEWOOD, KAVERION\nWARD: 4", ["THISTLEWOOD", "KAVERION"]),
    ("From: Thistlewood, Kaverion J.\nSent: Monday", ["Thistlewood", "Kaverion J."]),
])
def test_capitals_initials_and_surname_first_in_a_cued_place(text, found):
    got = [v for _r, v in names(text)]
    for value in found:
        assert value in got, names(text)
    out = masked(text)
    for value in found:
        for w in re.findall(r"[A-Za-z]{3,}", value):
            assert w not in out, (w, out)


@pytest.mark.parametrize("text", [
    "TO: ALL STAFF\nFROM: THE BOARD",
    "From: QRT DESK\nSubject: rota",
    "To: ZARVEX TRADING LTD\nSubject: invoice",
    "Client: ZARVEX\nMatter: lease",
    "ATTENTION: PRICE CHANGE\nThe new list is out.",
    "Contact: Kaverion, Finance",
    "Thanks, I will call you.",
    "Name: Thistlewood, 12 Quillfern Road",
])
def test_capitals_and_commas_that_are_no_name(text):
    got = [v for _r, v in names(text)]
    assert not [v for v in got if v not in ("Kaverion", "Thistlewood")], names(text)


# ------------------------------------------------------------------------------------------------ P10 glued labels

@pytest.mark.parametrize("text,value", [
    ("Your reference is ID-482211093 on the form.", "482211093"),
    ("Please quote Ref:482211093 in your reply.", "482211093"),
    ("Membership No.482211093 was renewed.", "482211093"),
    ("Call Tel:+442079460958 after six.", "+442079460958"),
])
def test_number_glued_to_its_label_is_masked(text, value):
    assert ("pii_digits", value) in pii_finds(text), pii_finds(text)
    assert value not in masked(text)


@pytest.mark.parametrize("text", [
    "The sum is USD:482211093 in total.",
    "See example.test/page-482211093 for more.",
    "The value 0.482211093222 was measured.",
    "At 12:482211093 the log shows it.",
    "Stock SKU-482211093 was shipped.",
    "The ratio 3.482211093 was used.",
    "Open www.example.test.482211093 in the browser.",
])
def test_number_after_a_mark_with_no_label_is_no_chain(text):
    assert not [f for f in pii_finds(text) if f[0] == "pii_digits"], pii_finds(text)


@pytest.mark.parametrize("text,value", [
    ("Logged at 12:30 482211093 by the desk.", "482211093"),
    ("Chat 14:05 07700 900123 left a message.", "07700 900123"),
    ("Pages 4-6 482211093 hold the number.", "482211093"),
])
def test_number_after_a_time_or_a_range_is_still_read(text, value):
    assert ("pii_digits", value) in pii_finds(text), pii_finds(text)


# ------------------------------------------------------------------------------------------------ P12 spaced codes

def test_two_letters_before_a_spaced_code_are_a_part_of_it():
    text = "The number QW 701015 J9 999 was checked."
    assert ("pii_code_chain", "QW 701015 J9 999") in pii_finds(text)
    assert_gone("QW 701015 J9 999", masked(text))


def test_label_word_before_a_spaced_code_stays():
    text = "Use REF 701015 J9 999 on the form."
    assert not [f for f in pii_finds(text) if "REF" in f[1]], pii_finds(text)
    out = masked(text)
    assert "REF" in out and "701015" not in out, out


@pytest.mark.parametrize("value", ["AB 123456 C", "AB 12 34 56 C", "AB 12 3456 C"])
def test_national_insurance_number_in_groups_is_masked(value):
    text = "Her number is " + value + " on the payslip."
    assert ("pii_nino_groups", value) in pii_finds(text)
    assert_gone(value, masked(text))


@pytest.mark.parametrize("text", [
    "Her number is QQ 123456 C on the payslip.",   # letters that the rules of the number refuse
    "Her number is AB 123456 E on the payslip.",   # no such last letter
    "CALL 0800 123 456 NOW for a quote.",
    "Room AB 12 on floor C is free.",
])
def test_groups_that_are_no_national_insurance_number(text):
    assert not [f for f in pii_finds(text) if f[0] in ("pii_nino_groups", "pii_code_chain")], pii_finds(text)


# ------------------------------------------------------------------------------------------------ P20 state codes

@pytest.mark.parametrize("state", ["OH", "ID", "OR", "IN", "ME", "OK", "HI"])
def test_state_code_that_is_also_a_word_joins_the_address_before_a_zip(state):
    value = "12 Quillfern Road, Dunbrook, " + state + " 99999"
    text = "Send it to " + value + " today."
    assert ("pii_street", value) in pii_finds(text), pii_finds(text)
    assert state + " 99999" not in masked(text)


def test_word_after_a_town_with_no_zip_is_no_state():
    for tail in ("ID 482211", "OK then", "OR 12 more"):
        text = "Send it to 12 Quillfern Road, Dunbrook, " + tail + " today."
        assert ("pii_street", "12 Quillfern Road, Dunbrook") in pii_finds(text), pii_finds(text)


# ------------------------------------------------------------------------------------------------ P31 speed

def test_long_run_of_capitals_is_read_in_linear_time():
    text = "Dear " + "X" * 32000 + " and Name: " + "Y" * 32000 + " " + "Zq" * 16000
    start = time.perf_counter()
    ens.short_text_names(text)
    assert time.perf_counter() - start < 2.0


def test_word_pattern_still_reads_names_with_marks():
    for word in ("Ng'ang'a", "Asante-Mensah", "Zarvenka", "McDunmore", "Élodie"):
        assert ens._WORD_RE.fullmatch(word), word
    assert ens._WORD_RE.fullmatch("QUILLFERN") is None
    assert ens._WORD_RE.match("Quillfern's").group() == "Quillfern"
