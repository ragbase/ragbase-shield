"""0.4.5, close-out of round 2 (persons and organisations), point 4 of LOST_VS_BASE.md: a company after a company cue
("at", "supplier", "client", "joined"...) whose first word is a given name of the lists.

0.4.4 masked "contact at <Name> Advisor Technology" with its cue rule. Round 1 put more given names in the lists, and
the cue rule refuses a phrase whose first word is a given name (so "our partner <Given> <Surname>" stays a person).
A role word inside the name ("Advisor") also stops the other company rules, so the whole company name became
readable. Now, in English only, a phrase of two words or more after the cue that ends with a generic company word
(Technology, Logistics, Products, Systems...) is a company even when its first word is a given name: a person's name
never ends with such a word. All texts are invented."""
from __future__ import annotations

import pytest

from ragbase_shield.engine import Masker, MemoryStore


def _mask(text: str, locale: str = "en") -> str:
    return Masker(MemoryStore(locale=locale), locale=locale, use_ner=False).mask(text).text


@pytest.mark.parametrize("text, words", [
    ("Our relationship contact at Orion Advisor Technology is helpful.", ("Orion", "Advisor", "Technology")),
    ("The supplier Rosalind Quarry Products sent the invoice.", ("Rosalind", "Quarry", "Products")),
    ("We renewed the licence with the vendor Talia Advisor Software last week.", ("Talia", "Advisor", "Software")),
    ("Since May she works at Jasper Advisor Logistics in Hull.", ("Jasper", "Advisor", "Logistics")),
])
def test_company_after_a_cue_that_starts_with_a_given_name_is_masked_whole(text, words):
    out = _mask(text)
    assert "COMPANY_A" in out, out
    for w in words:
        assert w not in out, out


@pytest.mark.parametrize("text, kept", [
    ("Our partner Orion Hale agreed the terms.", "PERSON_A"),
    ("We met at Jordan Webb's office on Monday.", "PERSON_A's office"),
    ("Our client Margaret Quarry signed the lease.", "PERSON_A"),
])
def test_a_person_after_a_cue_stays_a_person(text, kept):
    out = _mask(text)
    assert kept in out and "COMPANY" not in out, out


@pytest.mark.parametrize("text, expected", [
    ("Il a rejoint Claire Conseil Patrimoine en mai.", "Il a rejoint Claire Conseil Patrimoine en mai."),
    ("Le fournisseur Julien Transports Services a envoyé la facture.",
     "Le fournisseur PERSONNE_A a envoyé la facture."),
    ("Notre client Martin Durand a payé en retard.", "Notre client PERSONNE_A a payé en retard."),
])
def test_french_cue_rule_is_unchanged(text, expected):
    assert _mask(text, "fr") == expected
