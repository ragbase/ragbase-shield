"""v0.4.5 round 2 repair (review "leaks" S13): the last check of an answer (``Masker.scan``) reads English names as
the mask path does. A verb after a surname is not eaten ("Okonjo may complete" is not "May Okonjo" in another
order), and the initials of a known person in brackets after the name are found again, as in 0.4.4. Invented data.
"""
from __future__ import annotations

from ragbase_shield.engine import Masker, MemoryStore


def _m():
    m = Masker(MemoryStore(locale="en"), locale="en", use_ner=False)
    m.mask("Dear Ms Garside\n\nWe act for you, Ms May Garside of 9 Kiln Row, Hull HU1 1UU.\nFee earner: ZW\n\n"
           "Zenobia Whitlock\n")
    return m


def _found(m, text):
    return [text[s.start:s.end] for s in m.scan(text) if s.kind == "PERSON"]


def test_a_verb_after_the_surname_is_not_a_part_of_the_name():
    m = _m()
    found = _found(m, "The grace period ends in May. May Garside may complete in May.")
    assert "May Garside" in found and "Garside may" not in found, found
    found = _found(m, "Garside may complete. Garside will sign.")
    assert "Garside may" not in found and "Garside will" not in found and "Garside" in found, found


def test_the_surname_first_order_with_two_capitals_is_still_found():
    assert "Garside, May" in " ".join(_found(_m(), "Tenant: Garside, May (see the lease).")) or \
        "Garside" in _found(_m(), "Tenant: Garside, May (see the lease).")


def test_initials_in_brackets_after_the_name_are_found_by_the_last_check():
    found = _found(_m(), "Zenobia Whitlock (ZW) acts for him.")
    assert "Zenobia Whitlock" in found and "ZW" in found, found


def test_capitals_that_are_no_initials_context_are_not_found():
    assert "ZW" not in _found(_m(), "The ZW series of pumps is sold in the UK.")


def test_french_last_check_is_unchanged():
    m = Masker(MemoryStore(locale="fr"), locale="fr", use_ner=False)
    m.mask("Madame Clémence Morvandiau, demeurant 14 rue des Glycines, 59300 Valenciennes, a saisi le conseil.\n")
    t = "Morvandiau peut conclure. Clémence Morvandiau (CM) a signé."
    a = [(s.start, s.end, s.kind) for s in m.scan(t)]
    assert any(t[s:e] == "Morvandiau" or t[s:e] == "Clémence Morvandiau" for s, e, _k in a)
