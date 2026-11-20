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


def test_signature_table_next_of_kin_and_a_list_of_children():
    out, persons = _run("Notary Public\nPrint name: Isadora Kettleworth-Brack | Commission No. ZZ 000000\n"
                        "Next of kin:   Wilhelmus Doornbosch\n"
                        "Spouse ............... Ansel Varga\n"
                        "Children ............. Odalys, Peregrine and Philippa (DOB 09/10/2016)\n")
    assert {"Isadora Kettleworth-Brack", "Wilhelmus Doornbosch", "Ansel Varga"} <= set(persons)
    assert {"Odalys", "Peregrine", "Philippa"} <= set(persons)


def test_ranks_before_a_name():
    out, persons = _run("The report was taken by Deputy Merriweather Doane. DC Aldous Fairweather attended. "
                        "Trooper Kettleworth signed. Constable Wolstenholme and PC 4127 Halloran gave statements.\n")
    assert "Merriweather Doane" in persons and "Aldous Fairweather" in persons and "Kettleworth" in persons
    assert "Wolstenholme" in persons and "Halloran" in persons


def test_short_police_forms_need_a_full_name_and_courts_are_no_names():
    out, persons = _run("He appealed to the DC Circuit. DC Comics and PC World were sued. The PC Settings menu.\n")
    assert not persons


def test_label_values_that_are_not_persons():
    out, persons = _run("Full name: Not applicable\nSpouse: None\nName (print): Acme Holdings Ltd\n"
                        "Children: None, Not applicable\n"
                        "The Deputy Director General and the Inspector of Taxes agreed.\n")
    assert not persons
