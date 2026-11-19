"""v0.4.5 round 2, English person names, kind K05: a name after a person form label or a police rank.

Rule: the value of a form label whose value is a person (signature blocks "Print name", "Name (print)"; intake and
family forms "Full name", "Surname", "Spouse", "Children", "Next of kin"), after a colon, dot leaders or a column
gap; and a name after a police or sheriff rank (Police Regulations 2003 ranks and the CID forms; US Deputy, Trooper,
Marshal). Not a company, not a role or a dictionary phrase. Invented data only.
"""
from __future__ import annotations

from ragbase_shield.engine import Masker, MemoryStore


def _run(text: str) -> tuple[str, list[str]]:
    m = Masker(MemoryStore(locale="en"), locale="en", use_ner=False)
    res = m.mask(text)
    return res.text, [text[s.start:s.end] for s in res.spans if s.kind == "PERSON"]


def test_print_name_in_a_signature_table():
    out, persons = _run("Notary Public\nPrint name: Corvina Mallory-Strand | Commission No. ZZ 000000\n")
    assert "Corvina Mallory-Strand" in persons


def test_dot_leaders_and_one_word_child_name():
    out, persons = _run("Spouse ............... Tobiah Quenell\nChildren ............. Ziva (DOB 01/02/2015)\n")
    assert "Tobiah Quenell" in persons and "Ziva" in persons


def test_ranks_before_a_name():
    out, persons = _run("The report was taken by Deputy Holloway Brackenridge. DC Quillan Ormerod attended. "
                        "Trooper Venn signed.\n")
    assert "Holloway Brackenridge" in persons and "Quillan Ormerod" in persons and "Venn" in persons


def test_label_values_that_are_not_persons():
    out, persons = _run("Full name: Not applicable\nSpouse: None\nName (print): Acme Holdings Ltd\n"
                        "The Deputy Director General and the Inspector of Taxes agreed.\n")
    assert not persons
