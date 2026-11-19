"""v0.4.5 round 2 (orgs group): the defects of the hostile review, each with a test (every name is invented).

- B1: the definition patterns are bounded, so a long run of clause numbers takes linear time.
- B2: a bracket nickname or brand alias after a person or a company is a short name, not a defined term.
- B3: court practices, named operations and public health programmes that end in a sector head stay readable.
- S1: a contract word that is the surname of a person of the text stays a name.
- S3: a company name ends before a possessive and before a job title ("... Ltd's Finance Director").
- S5: initials in brackets after a company name are its short name and keep the same code.
"""
from __future__ import annotations

import time

import pytest

from ragbase_shield.engine import Masker, MemoryStore, en_orgs


def mask(text: str, lang: str = "en") -> str:
    return Masker(MemoryStore(locale=lang), locale=lang, use_ner=False, language=lang).mask(text).text


# ------------------------------------------------------------------------------------------------------------ B1
def test_definition_patterns_take_linear_time():
    from ragbase_shield.engine import locale as lc
    text = '"X" ' + "1." * 100000
    t0 = time.perf_counter()
    en_orgs.DefinedTerms(text, lc.bundle("en"))
    assert time.perf_counter() - t0 < 1.0


def test_whole_mask_of_a_long_clause_number_run_is_fast():
    # round 1 takes about 1.5 s on this 200,000-character text on a laptop; the quadratic pattern took minutes
    text = '"X" ' + "1." * 100000
    t0 = time.perf_counter()
    mask(text)
    assert time.perf_counter() - t0 < 6.0


# ------------------------------------------------------------------------------------------------------------ B2
@pytest.mark.parametrize("text, gone", [
    ('Henrietta Mary Quenby ("Hettie") lived at the farm. Hettie left in 2019.', ["Hettie"]),
    ('The claimant, Elizabeth Hollenby ("Betsy"), was injured. Betsy was off work.', ["Betsy"]),
    ('Lunefield Holdings Ltd (the "Marrowvane Group") is the parent. The Marrowvane Group owns 80%.',
     ["Marrowvane"]),
])
def test_bracket_nickname_or_brand_alias_is_masked(text, gone):
    out = mask(text)
    for word in gone:
        assert word not in out, out


@pytest.mark.parametrize("text, kept", [
    ('The tools and stock (collectively, the "Assets") are sold. The Assets are sold as is.', ["Assets"]),
    ('The buyer (hereinafter called the "Purchaser") shall pay. The Purchaser may assign.', ["Purchaser"]),
])
def test_plain_defined_terms_stay_readable(text, kept):
    out = mask(text)
    for k in kept:
        assert k in out, out


# ------------------------------------------------------------------------------------------------------------ B3
@pytest.mark.parametrize("text, kept", [
    ("The Chancery Practice of the court differs from the county court.", "Chancery Practice"),
    ("The Admiralty Practice was explained by the registrar.", "Admiralty Practice"),
    ("The patient underwent Mohs Surgery on the left cheek.", "Mohs Surgery"),
    ("He needed Bankart Surgery after the fall.", "Bankart Surgery"),
    ("She was eligible for Medicaid Home Care services.", "Medicaid Home Care"),
    ("He received Medicare Urgent Care coverage.", "Medicare Urgent Care"),
    ("The Probate Practice guide sets the fees.", "Probate Practice"),
])
def test_legal_and_medical_phrases_stay_readable(text, kept):
    out = mask(text)
    assert kept in out, out


def test_named_dental_practice_is_still_masked():
    out = mask("Records were requested from Tullagreen Dental Practice on 2 May.")
    assert "Tullagreen" not in out, out


# ------------------------------------------------------------------------------------------------------------ S1
@pytest.mark.parametrize("text, gone", [
    ("Daniel Holder signed the note. Holder then left for Spain.", "Holder then"),
    ("Ruth Maker signed the lease and Maker then moved out.", "Maker then"),
])
def test_contract_word_surname_stays_a_name(text, gone):
    out = mask(text)
    assert gone not in out, out


# ------------------------------------------------------------------------------------------------------------ S3
@pytest.mark.parametrize("text, kept", [
    ("Quenby Ltd's Finance Director signed the accounts.", "Finance Director"),
    ("Ostravel Group's Care Manager wrote to the family.", "Care Manager"),
])
def test_company_name_stops_before_a_job_title(text, kept):
    out = mask(text)
    assert kept in out, out


# ------------------------------------------------------------------------------------------------------------ S5
def test_initials_alias_keeps_the_company_code():
    out = mask('Durnamoy Freight Solutions Limited ("DFS") ships the goods. DFS invoiced late.')
    assert "DFS" not in out and "COMPANY_B" not in out, out


@pytest.mark.parametrize("text", [
    "La Chancery Practice anglaise ne s'applique pas en France.",
    "M. Holder, demeurant à Nantes, est le bénéficiaire du billet.",
])
def test_french_output_does_not_use_the_english_rules(text, monkeypatch):
    def boom(*a, **k):
        raise AssertionError("an English rule ran on French text")

    for name in ("rule_sector_heads", "DefinedTerms", "surnames_of", "role_follows"):
        monkeypatch.setattr(en_orgs, name, boom)
    Masker(MemoryStore(locale="fr"), locale="fr", use_ner=False, language="fr").mask(text)
