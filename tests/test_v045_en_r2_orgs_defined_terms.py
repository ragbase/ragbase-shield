"""v0.4.5 round 2 (orgs group): contract words that are not organisations, and US states that are not people.

Rules and sources (every name below is invented):
- A quoted capitalised term introduced by a definition pattern ('(the "X")', '("X")', '(each a "X")',
  '(hereinafter "X")', '"X" means') is a defined term of the contract and stays readable, when every significant
  word of it is a plain word of the language. A bracket term that repeats a word of the party name it follows, that
  is the initials of that name, or that holds a first name, a nickname or a coined word is a short name, and is
  masked with the party.
- Role words of negotiable instruments (UCC Article 3: maker, holder, payee), of secured transactions (Article 9)
  and the deal terms of an asset or share purchase (closing, purchase price) stay readable in a text that reads like
  a contract (a definition, a drafting word, or two such words), never when the word is the surname of a person of
  the text.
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
    ("The Quenby Mills LLC purchase price is due at Closing under Section 2.3 of this Agreement.", ["at Closing"]),
    ("The Holder may assign this Note. Payment is due at Closing.", ["at Closing"]),
    ('Vardock Freight Inc. ("Buyer") and Ostravel Rail LLC ("Seller") agree that Closing occurs on 3 June. Buyer '
     'shall pay the Deposit at Closing.', ["that Closing occurs", "at Closing."]),
    ("All the issued shares (the \"Sale Shares\") pass at Completion. The Sale Shares are fully paid.",
     ["at Completion"]),
])
def test_contract_words_stay_readable(text, kept):
    out = mask(text)
    for k in kept:
        assert k in out, out


def test_closing_stays_readable_across_the_files_of_a_dossier():
    store = MemoryStore(locale="en")
    mask('Lunefield Tools LLC ("Seller") shall deliver the stock at Closing.', store=store)
    out = mask("Please confirm the wire for Closing on Friday. The Closing checklist is attached.", store=store)
    assert "Closing on Friday" in out and "The Closing checklist" in out, out


def test_alias_that_repeats_the_party_name_is_still_masked():
    out = mask('This lease is made with Ostravel Brook Capital Partners ("Ostravel") for ten years. '
               'Ostravel shall pay the rent.')
    assert "Ostravel" not in out, out


def test_defined_terms_from_a_definition():
    from ragbase_shield.engine import locale as lc
    dt = en_orgs.DefinedTerms('Seller shall deliver the goods (the "Delivered Goods") and Varrow Mills Ltd '
                              '("Varrow") shall pay. "Holdback Amount" means 10% of the price.', lc.bundle("en"))
    assert dt.covers("Delivered Goods") and dt.covers("the Holdback Amount")
    assert not dt.covers("Varrow") and not dt.covers("Varrow Mills")
    assert dt.covers("Closing") and dt.covers("Holder")  # contract words in a text that reads like a contract


def test_contract_word_alone_in_a_letter_is_not_a_term():
    from ragbase_shield.engine import locale as lc
    dt = en_orgs.DefinedTerms("Thank you for your call about the fence on Monday.", lc.bundle("en"))
    assert not dt.covers("Holder")


@pytest.mark.parametrize("text", [
    "Florida Bar Association sent a letter to the claimant.",
])
def test_us_states_are_not_people(text):
    out = mask(text)
    assert "PERSON_" not in out, out


@pytest.mark.parametrize("surface, expected", [
    ("Florida", True), ("NEW MEXICO", True), ("Texas Workforce Commission", True),
    ("Ohio Secured Records Office", True), ("Georgia Pellmore", False), ("Virginia Quenby", False),
    ("Dakota Rennard", False),
])
def test_state_not_person(surface, expected):
    from ragbase_shield.engine import locale as lc
    assert en_orgs.state_not_person(surface, lc.plain_vocab_word) is expected


def test_person_named_like_a_state_is_still_masked():
    out = mask("Georgia Pellmore signed the lease and Nevada Ostrav witnessed it.")
    assert "Pellmore" not in out and "Ostrav" not in out, out


@pytest.mark.parametrize("text", [
    "La société Maker & Fils (ci-après « Maker ») livrera la marchandise.",
    "Le prix (le « Prix ») sera payé à la Closing par virement.",
    "Madame Florida Durand demeure à Lyon.",
    "Le bénéficiaire, Mme Margot Lune (« Margo »), a renoncé à la succession.",
])
def test_french_text_never_reaches_the_english_rules(text, monkeypatch):
    def boom(*a, **k):
        raise AssertionError("an English rule ran on French text")

    for name in ("drop_contract_terms", "state_not_person", "DefinedTerms", "place_after_short_form",
                 "surnames_of"):
        monkeypatch.setattr(en_orgs, name, boom)
    Masker(MemoryStore(locale="fr"), locale="fr", use_ner=False, language="fr").mask(text)
