"""v0.4.5 round 2 (orgs group): contract words that are not organisations, and US states that are not people.

Rules and sources (no value of any test set; every name below is invented):
- A quoted capitalised term introduced by a definition pattern ('(the "X")', '("X")', '(each a "X")',
  '(hereinafter "X")', '"X" means') is a defined term of the contract: it stays readable, unless its words repeat
  words of the party name it follows (then it is that party's short name and is masked with it).
- Role words of negotiable instruments (Uniform Commercial Code Article 3: maker, holder, payee, drawer, drawee,
  indorser), of secured transactions (Article 9: debtor, secured party, obligor) and the deal terms of an asset or
  share purchase (closing, purchase price, purchased assets, excluded assets, effective date) stay readable even
  where the text does not define them.
- The 50 US state names and the District of Columbia are never a person on their own; a state name followed by a
  public-body word is a public body.
"""
from __future__ import annotations

import pytest

from ragbase_shield.engine import Masker, MemoryStore, en_orgs


def mask(text: str, lang: str = "en", store=None) -> str:
    store = store or MemoryStore(locale=lang)
    return Masker(store, locale=lang, use_ner=False, language=lang).mask(text).text


@pytest.mark.parametrize("text, kept", [
    ('The closing of the sale (the "Closing") shall take place on the date below. The price is due at Closing.',
     ["Closing", "at Closing"]),
    ('The price of the shares (the "Purchase Price") is due at Completion. The Purchase Price is final.',
     ["Purchase Price"]),
    ('FOR VALUE RECEIVED, Corvane Lending, LLC ("Maker") promises to pay to the order of Harlow Pine, LLC '
     '("Holder") at such place as Holder may designate. Holder\'s account is at the bank.',
     ['"Holder"', "as Holder may", "Holder's account"]),
    ('The assets listed in Schedule 2 (together, the "Transferred Assets") pass to the buyer. The Transferred '
     'Assets include the tools.', ["Transferred Assets include"]),
    ('Ellery Quarry Ltd (hereinafter referred to as the "Supplier") shall deliver the stone.', ["Supplier"]),
    ('"Excluded Liabilities" means every debt of the seller that arose before the transfer.',
     ["Excluded Liabilities"]),
    ('THE PURCHASE PRICE SHALL BE PAID AT CLOSING BY WIRE.', ["PURCHASE PRICE", "CLOSING"]),
])
def test_defined_terms_stay_readable(text, kept):
    out = mask(text)
    for k in kept:
        assert k in out, out


def test_alias_that_repeats_the_party_name_is_still_masked():
    out = mask('This lease is made with Brightwater Hollow Capital Partners ("Brightwater") for ten years. '
               'Brightwater shall pay the rent.')
    assert "Brightwater" not in out, out


def test_defined_terms_found_from_a_definition():
    dt = en_orgs.DefinedTerms('Seller shall deliver the goods (the "Delivered Goods") and Varrow Mills Ltd '
                              '("Varrow") shall pay. "Holdback Amount" means 10% of the price.')
    assert dt.covers("Delivered Goods") and dt.covers("the Holdback Amount")
    assert not dt.covers("Varrow")
    assert dt.covers("Closing") and dt.covers("Holder")  # contract words without a definition
    assert not dt.covers("Varrow Mills")


def test_person_after_a_title_stays_a_person():
    out = mask("Dear Mr Holder, thank you for your letter about the fence.")
    assert "Holder" not in out, out


@pytest.mark.parametrize("text", [
    "Signed at Tampa, Florida on the first of December.",
    "Bring your Florida driver license to the signing.",
    "Florida law governs this agreement and the courts of Florida have jurisdiction.",
    "The fee was paid to the Georgia Secured Records Registry on Monday.",
    "The notice was filed with the Nevada Department of Business on time.",
])
def test_us_states_are_not_people(text):
    out = mask(text)
    assert "PERSON_" not in out, out


@pytest.mark.parametrize("surface, expected", [
    ("Florida", True), ("NEW MEXICO", True), ("Texas Workforce Commission", True),
    ("Florida Secured Transaction Registry", True), ("Georgia Whitcombe", False), ("Virginia Ashby", False),
    ("Dakota Rennick", False),
])
def test_state_not_person(surface, expected):
    from ragbase_shield.engine import locale as lc
    assert en_orgs.state_not_person(surface, lc.plain_vocab_word) is expected


def test_person_named_like_a_state_is_still_masked():
    out = mask("Georgia Whitcombe signed the lease and Virginia Ashby witnessed it.")
    assert "Whitcombe" not in out and "Ashby" not in out, out


def test_short_form_of_a_company_before_county_is_the_county():
    store = MemoryStore(locale="en")
    mask("The seller is KESTREL BAY CANVAS LLC of Florida.", store=store)
    out = mask("The case was filed in the County Court in and for Kestrel County, Florida. Kestrel Bay Canvas "
               "LLC was served.", store=store)
    assert "Kestrel County" in out and "Kestrel Bay" not in out, out


@pytest.mark.parametrize("text", [
    "La société Maker & Fils (ci-après « Maker ») livrera la marchandise.",
    "Le prix (le « Prix ») sera payé à la Closing par virement.",
    "Madame Florida Durand demeure à Lyon.",
])
def test_french_text_never_reaches_the_english_rules(text, monkeypatch):
    def boom(*a, **k):
        raise AssertionError("an English rule ran on French text")

    for name in ("drop_contract_terms", "state_not_person", "DefinedTerms", "place_after_short_form"):
        monkeypatch.setattr(en_orgs, name, boom)
    Masker(MemoryStore(locale="fr"), locale="fr", use_ner=False, language="fr").mask(text)
