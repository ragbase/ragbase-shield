"""0.4.5, close-out of round 2 (persons and organisations), point 3 of LOST_VS_BASE.md: a preferred given name in the
cell or list item right after a person's full name ("<Given> <Surname>, <Preferred>, <e-mail>").

The rule "Surname, Given" (a header or a signature: "Thurlowe, Priya") read "<Surname>, <Preferred>" as one name;
the full name before it won, and the preferred name after the comma was left readable (0.4.4 masked it). Now, when
a given name stands right before the surname, the surname closes that full name, and a given name of the lists
after the comma is a person mention of its own. All texts are invented."""
from __future__ import annotations

import pytest

from ragbase_shield.engine import Masker, MemoryStore


def _mask(text: str, locale: str = "en") -> str:
    return Masker(MemoryStore(locale=locale), locale=locale, use_ner=False).mask(text).text


@pytest.mark.parametrize("text, short", [
    ("Name, Preferred name, Email\nCharlotte Quennell, Charlie, c.q@harrowmede.example", "Charlie"),
    ("Employee, Known as, Start date\nTheodore Ashwick, Teddy, 4 May 2026", "Teddy"),
    ("Attendees: Margaret Ellory, Peggy, and the tenant.", "Peggy"),
])
def test_the_preferred_name_after_the_full_name_is_masked(text, short):
    out = _mask(text)
    assert short not in out, out
    assert "Quennell" not in out and "Ashwick" not in out and "Ellory" not in out, out


@pytest.mark.parametrize("text, kept", [
    ("Thurlowe, Priya\nHead of Legal", "PERSON_A\nHead of Legal"),
    ("Signed: Okonkwo, Adaeze", "Signed: PERSON_A"),
])
def test_the_surname_first_order_still_gives_one_name(text, kept):
    assert _mask(text) == kept


@pytest.mark.parametrize("text, expected", [
    ("Liste des présents : Kervadec, Maëlle ; Morvan, Yann.", "Liste des présents : Kervadec, Maëlle ; Morvan, Yann."),
    ("Charlotte Kervadec, Charlie, c.k@exemple.fr", "PERSONNE_A, Charlie, EMAIL_1"),
])
def test_french_is_unchanged(text, expected):
    assert _mask(text, "fr") == expected
