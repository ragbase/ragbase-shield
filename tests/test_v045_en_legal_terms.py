"""v0.4.5 (legal, kind d): defined terms, roles, headings and document titles are not names. Invented data only.

Rules tested:
- a company suffix word followed by an office word is a job title ("Chief Financial Officer"), so the defined
  term after it ("Licensee") is never linked to a company;
- a company suffix word followed by a document word, with no distinctive word, is a contract title ("Master Hosting
  and Support Services Agreement"); a title word such as "Master" before it is not a person title there;
- capital headings: a clause number and capital words alone on a line ("12. GOVERNING LAW"), or a line of
  capital dictionary words when the next line opens with a clause number; standard privilege markings ("WITHOUT PREJUDICE SAVE AS TO COSTS", "ATTORNEY WORK
  PRODUCT") are whitelisted; a two-letter legal form before a preposition in capitals ("AS TO") is a word;
- a class or collective a pleading defines ('(the "Ohio Class")', FRCP 23, 29 U.S.C. 216(b)) is a defined term;
- "HM ..." Crown bodies (gov.uk names) are public bodies;
- real company names in the same places stay masked; French texts keep their rules.
"""
from __future__ import annotations

import pytest

from ragbase_shield.engine import Masker, MemoryStore
from ragbase_shield.engine import locale as lc


def orgs(text: str) -> list[str]:
    return [text[s.start:s.end] for s in lc.detect_names_en(text) if s.kind == "ORG"]


def masked(text: str) -> str:
    return Masker(MemoryStore(locale="en"), locale="en", language="en", use_ner=False).mask(text).text


def test_job_title_is_not_a_company():
    text = "Notice goes to Brasklin Holdings LLC, Attention: Olwen Varga, Chief Financial Officer."
    assert not any("Financial" in o for o in orgs(text))
    assert "Chief Financial Officer" in masked(text)


def test_defined_party_term_is_not_linked_through_a_job_title():
    m = Masker(MemoryStore(locale="en"), locale="en", language="en", use_ner=False)
    out = m.mask('Brasklin Holdings LLC ("Licensee") shall notify Licensee\'s Chief Financial Officer. '
                 "Licensee shall pay the fees.").text
    assert out.count("Licensee") == 3 and "Brasklin" not in out


def test_contract_title_is_not_a_company_or_a_person():
    text = 'This Master Hosting and Support Services Agreement (the "Agreement") binds the parties.'
    out = masked(text)
    assert "Master Hosting and Support Services Agreement" in out


def test_company_named_in_a_contract_title_is_still_masked():
    assert any("Brasklin" in o for o in orgs("The Brasklin Consulting Services Agreement was signed."))


@pytest.mark.parametrize("text, heading", [
    ("4. PROFESSIONAL SERVICES\nThe supplier will provide the services.", "PROFESSIONAL SERVICES"),
    ("12. GOVERNING LAW\nThis agreement is governed by the law of Oregon.", "GOVERNING LAW"),
    ("WITHOUT PREJUDICE SAVE AS TO COSTS\nDear Sirs,", "WITHOUT PREJUDICE SAVE AS TO COSTS"),
    ("PRIVILEGED: ATTORNEY WORK PRODUCT\nClient: file note.", "ATTORNEY WORK PRODUCT"),
    ("CONSULTING SERVICES\n7.1 The Supplier shall act with care.", "CONSULTING SERVICES"),
])
def test_headings_are_not_companies(text, heading):
    assert heading in masked(text)


def test_company_name_in_capitals_is_still_masked():
    out = masked("1. BRASKLIN CONSULTING\nBrasklin Consulting sent the invoice.")
    assert "BRASKLIN" not in out and "Brasklin" not in out


def test_two_letter_form_before_a_noun_is_still_a_form():
    assert any("KESTROW" in o for o in orgs("PAYMENT FROM KESTROW SHIPPING AS RECEIVED"))


def test_defined_class_and_collective_are_not_companies():
    text = ('Plaintiffs sue for all hourly staff (the "Ohio Class") and the drivers (the "FLSA Collective"). '
            "The Ohio Class and the FLSA Collective seek pay. The FLSA claim is timely.")
    out = masked(text)
    assert out.count("Ohio Class") == 2 and out.count("FLSA Collective") == 2 and out.count("FLSA") == 3


def test_class_named_after_a_company_is_not_protected():
    from ragbase_shield.engine.normalize import fold, tokens
    text = 'All former staff (the "Brasklin Class") are members.'
    f = fold(text)
    iv = lc.protected_intervals_en(text, f, tokens(f.text))
    assert not any("Brasklin" in text[s:e] for s, e in zip(iv._starts, iv._ends))


def test_crown_bodies_are_public():
    text = "The title is registered at HM Land Registry and tax is due to HM Revenue and Customs."
    out = masked(text)
    assert "HM Land Registry" in out and "HM Revenue and Customs" in out


def test_french_heading_and_company_unchanged():
    m = Masker(MemoryStore(locale="fr"), locale="fr", language="fr", use_ner=False)
    out = m.mask("ARTICLE 12. LOI APPLICABLE\nLa société Brasklin Conseil SAS, représentée par son directeur "
                 "financier M. Olwen Varga, accepte.").text
    assert "Brasklin" not in out and "Varga" not in out
    assert "LOI APPLICABLE" in out
