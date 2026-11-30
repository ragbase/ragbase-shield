"""Regression coverage for the round 3 English PII repairs."""
from dataclasses import replace

import pytest

from ragbase_shield.engine import Masker, MemoryStore
from ragbase_shield.engine import detectors as det
from ragbase_shield.engine import en_short_names as ens

PAIR = "Kaverion Thistlewood"
PADDING = " The minutes were reviewed and the agenda was approved." * 25


def short_names(text, **kwargs):
    return {(rule, text[start:end]) for start, end, rule in ens.short_text_names(text, **kwargs)}


def mask(text, *, ner=None, use_ner=False):
    masker = Masker(MemoryStore(locale="en"), locale="en", language="en", use_ner=use_ner, ner=ner)
    return masker.mask(text).text


def pii_values(text, rule):
    return {text[c.start:c.end] for c in det.detect_candidates(text, lang="en") if c.detector == rule}


@pytest.mark.parametrize("separator,prefix", [
    ("\n", ""), ("\n", "- "), ("\n", "* "), ("\r\n", "- "), ("\n", "12. "), ("\n", "(a) "),
])
def test_p03_a_pair_at_later_line_start(separator, prefix):
    text = f"The minutes follow.{separator}{prefix}{PAIR}, director of the company and chair of the board.{PADDING}"
    assert ("short_pair", PAIR) in short_names(text)
    assert mask(text) == text.replace(PAIR, "PERSON_A")


@pytest.mark.parametrize("affiliation", ["of Quillfern Holdings", "for Quillfern Properties", "of Quillfern Bank"])
def test_p01_b_affiliation_keeps_person_pair(affiliation):
    text = f"{PAIR} {affiliation} signed the lease."
    assert ("short_pair", PAIR) in short_names(text)
    assert mask(text).startswith("PERSON_A ")


@pytest.mark.parametrize("suffix", ["Commercial Banking", "Properties", "& Co", "and Sons"])
def test_p01_b_company_suffix_refuses_person_pair(suffix):
    assert ("short_pair", PAIR) not in short_names(f"{PAIR} {suffix} signed the lease.")


@pytest.mark.parametrize("given,local", [("Mark", "mark.smith"), ("Rose", "rose.hill")])
def test_p01_c_first_name_that_is_also_an_english_word(given, local):
    text = f"{given} confirmed the figures. Contact {local}@example.test for details."
    assert ("short_email_name", given) in short_names(text)
    assert mask(text).startswith("PERSON_A confirmed")


@pytest.mark.parametrize("local", ["field.ops", "price-desk", "quick.intake"])
def test_p01_c_shared_mailboxes_stay_shared(local):
    assert ens._shared_local(local)


@pytest.mark.parametrize("surname,local", [
    ("Thistlewood", "ab.thistlewood"),
    ("Varnock", "sa.varnock"),
    ("Quellbank", "kaverionquellbank"),
    ("Varnockhome", "kaverionvarnockhome"),
    ("Quellcare", "kaverionquellcare"),
    ("Varnocktech", "kaverionvarnocktech"),
    ("Quellmedia", "kaverionquellmedia"),
])
def test_p26_i_initials_and_surnames_with_company_word_endings(surname, local):
    text = f"{surname} confirmed the figures. Contact {local}@example.test for details."
    assert ("short_email_name", surname) in short_names(text)
    assert mask(text).startswith("PERSON_A confirmed")


def test_p26_i_joined_mailbox_surname_also_names_a_place(monkeypatch):
    bundle = ens._b()
    monkeypatch.setattr(ens, "_b", lambda: replace(bundle, places=bundle.places | {"dunvarrobank"}))
    text = "Dunvarrobank confirmed the figures. Contact kaveriondunvarrobank@example.test for details."
    assert ("short_email_name", "Dunvarrobank") in short_names(text)
    assert mask(text).startswith("PERSON_A confirmed")
    assert not short_names(text.replace("kaveriondunvarrobank", "office.dunvarrobank"))


@pytest.mark.parametrize("local", [
    "quillfern.ltd", "quillfern.llp", "quillfernltd", "quillfernllc", "quillfernllp",
    "quillfernplc", "quillferninc", "quillfernholdings",
])
def test_p26_i_company_mailboxes_stay_shared(local):
    assert ens._shared_local(local)


def test_p03_d_second_pair_signal_only_without_model():
    text = f"We met {PAIR} about the new plan.{PADDING}"
    assert ("short_pair", PAIR) not in short_names(text)
    assert ("short_pair", PAIR) not in short_names(text, model=False)
    assert ("short_pair", PAIR) in short_names(text, model=True)
    assert mask(text) == text
    assert mask(text, use_ner=True, ner=lambda _: []) == text.replace(PAIR, "PERSON_A")


def test_p03_d_pair_yields_to_model_find():
    text = f"We met {PAIR} about the new plan.{PADDING}"
    start = text.index(PAIR)
    assert mask(text, use_ner=True, ner=lambda _: [(start, start + len(PAIR), "ORG")]) == text.replace(
        PAIR, "COMPANY_A")


@pytest.mark.parametrize("text", ["The NSW 2019 floods continued.", "the VIC 2021 review was published."])
def test_p08_e_state_followed_by_year(text):
    assert not pii_values(text, "pii_postcode_au")
    assert mask(text) == text


@pytest.mark.parametrize("text,value", [
    ("VIC 9999", "9999"),
    ("Dunvale NSW 2019", "2019"),
    ("Send it to 12 Quillfern Road, NSW 2019 today.", "2019"),
])
def test_p08_e_state_postcodes_still_detected(text, value):
    assert pii_values(text, "pii_postcode_au") == {value}


@pytest.mark.parametrize("separator", ["\u00a0", "\u202f", " "])
def test_p12_f_nino_with_spaces(separator):
    value = separator.join(("AB", "000000", "C"))
    text = f"The sample identifier is {value}."
    assert pii_values(text, "pii_nino_groups") == {value}
    assert mask(text) == "The sample identifier is IDENT_1."


def test_p01_g_public_office_example_uses_office_nouns():
    assert not short_names("the Dyrektor Izby w Dunbrovie")
