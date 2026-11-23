"""0.4.5 round 2 close-out (persons and organisations), point N9: two forms of company names are one span.

- "<Name>, Chartered" (the professional corporation form of the District of Columbia, Illinois, Kansas and other US
  states, in the ISO 20275 ELF list as "Chartered"): round 2 covered the form only when another rule had found the
  name, so "Pellowby, Chartered" stayed readable. After a comma, with no capitalised word after it ("Chartered
  Accountants" is a profession), "Chartered" is now a legal form that makes the name a company; decided change (1)
  masks the form with the name.
- An ordinal word at the start of a bank name ("Second Harbor Bank, National Association"): the walk back over the
  name stopped before the ordinal, so "Second" stayed readable. An ordinal right before the name (no comma) is now
  the first word of the name.
Invented names only.
"""
from __future__ import annotations

import pytest

from ragbase_shield.engine import Masker, MemoryStore


def _mask(text: str, lang: str = "en") -> str:
    return Masker(MemoryStore(locale=lang), locale=lang, use_ner=False).mask(text).text


@pytest.mark.parametrize("text, gone", [
    ("Invoice from Pellowby, Chartered.", ["Pellowby", "Chartered"]),
    ("Advice from Pellowby Quist, Chartered, was sent.", ["Pellowby", "Quist", "Chartered"]),
    ("Second Harbor Bank, National Association, is the lender.", ["Second", "Harbor"]),
    ("Third Coastline Bank, National Association signed.", ["Third", "Coastline"]),
    ("The note is held by Fifth Quillmere Bank.", ["Fifth", "Quillmere"]),
])
def test_company_forms_are_one_span(text, gone):
    out = _mask(text)
    for w in gone:
        assert w not in out, out


@pytest.mark.parametrize("text, kept", [
    ("She trained as a Chartered Accountant in 2009.", "Chartered Accountant"),
    ("The Second Defendant, Harbor Bank, objects.", "The Second Defendant,"),
    ("She is a chartered surveyor.", "chartered surveyor"),
    ("The second bank, Kestrel Bank, replied.", "The second bank,"),
])
def test_profession_words_and_ordinals_outside_a_name_stay_readable(text, kept):
    out = _mask(text)
    assert kept in out, out


def test_french_company_with_an_ordinal_is_not_read_by_this_rule():
    out = _mask("La Deuxième Banque Coastline SA a écrit.", lang="fr")
    assert "a écrit" in out
