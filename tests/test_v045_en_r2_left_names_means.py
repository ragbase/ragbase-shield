"""0.4.5 round 2 close-out (persons and organisations), point P1 of LOST_VS_BASE.md: a "means" clause that gives
the short name of a person or of a company ("'Marc' means Marcus Thelwell", '"Kestrelmoor" means Kestrelmoor
Holdings Ltd') does not define a contract term. The quoted short name is a name: 0.4.4 and round 1 masked it, the
first merge of round 2 left it readable (the defined-term filter of ``en_orgs`` took every "X means" term).

A term made of plain words, or defined by a phrase that starts with a plain word or in lower case ('"Business
Day" means a day ...', '"Will" means the last will ...', '"Tranche" means each tranche ...'), stays a defined term
and readable. Invented names only.
"""
from __future__ import annotations

import pytest

from ragbase_shield.engine import Masker, MemoryStore
from ragbase_shield.engine import en_orgs, locale as lc


def _mask(text: str, lang: str = "en") -> str:
    return Masker(MemoryStore(locale=lang), locale=lang, use_ner=False).mask(text).text


@pytest.mark.parametrize("text, name", [
    ("Use 'Marc' and never 'Jordan'. 'Marc' means Marcus Thelwell, Director of Sales. Marc's approval is needed.",
     "Marc"),
    ("Naming note: 'Chris' means Christopher Ndukwe, Regional Manager.", "Chris"),
    ("'Orla' means Orla Kinsella-Rowe. Orla agreed the plan.", "Orla"),
    ("In this pack 'Petra' means Petra Valdane, Head of Sales. Ask Petra first.", "Petra"),
])
def test_quoted_first_name_defined_as_a_person_is_masked(text, name):
    out = _mask(text)
    assert f"'{name}'" not in out, out
    assert f" {name} " not in out and f"{name}'s" not in out, out


def test_quoted_company_short_name_defined_by_means_is_masked():
    out = _mask("\"Kestrelmoor\" means Kestrelmoor Holdings Ltd, the buyer. Kestrelmoor pays the price.")
    assert "Kestrelmoor" not in out, out
    assert "means" in out and "the buyer" in out


@pytest.mark.parametrize("text, term", [
    ("'Business Day' means a day other than a Saturday or Sunday.", "Business Day"),
    ("\"Agreement\" means the share purchase agreement dated 1 May 2026.", "Agreement"),
    ("\"Will\" means the last will and testament of the deceased.", "Will"),
    ("\"Grant\" means the grant of an option under clause 4.", "Grant"),
    ("1.4 \"Tranche\" means each tranche of the Loan.", "Tranche"),
    ("\"Property\" means Plot 4 at the end of Long Lane, Chewton.", "Property"),
    ("\"Seller\" means Vantage Ridge Holdings Ltd, a company registered in England.", "Seller"),
])
def test_contract_terms_defined_by_means_stay_readable(text, term):
    out = _mask(text)
    assert term in out, out


def test_defined_terms_object_keeps_plain_terms_and_drops_short_names():
    b = lc.bundle("en")
    text = ("1.1 \"Completion Date\" means 4 June 2026. 1.2 \"Marc\" means Marcus Thelwell. 1.3 \"Kestrelmoor\" means "
            "Kestrelmoor Holdings Ltd. 1.4 \"Escrow Letter\" means the letter in Schedule 2.")
    terms = en_orgs.DefinedTerms(text, b)
    assert terms.covers("Completion Date") and terms.covers("the Escrow Letter")
    assert not terms.covers("Marc") and not terms.covers("Kestrelmoor")


def test_french_means_like_clause_is_not_touched():
    # the defined-term filter is English only: a French definition keeps the 0.4.4 reading
    out = _mask("« Marc » désigne Marc Durandeau, gérant de la société. Marc a signé le contrat.", lang="fr")
    assert "Durandeau" not in out
