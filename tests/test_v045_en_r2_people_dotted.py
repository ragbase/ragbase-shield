"""v0.4.5 round 2, English person names, kind K04: dotted initials before a surname and a middle initial.

Rule (English name order: initials then surname, "J. R. Smith"; a middle initial between given name and surname):
one to three capitals with dots, with or without spaces, before a surname-shaped word are part of the person; a
given name, a middle initial and a surname are a person even when the lexicon does not know the given name. Not a
lettered heading ("B. Remedies"), a label ("Schedule A."), a legal form after a company (", P.A."), or the
abbreviations of a citation ("Fed. R. Civ. P. 23"). English only (French writes "J.-P. Martin"). Invented data only.
"""
from __future__ import annotations

from ragbase_shield.engine import Masker, MemoryStore


def _run(text: str) -> tuple[str, list[str]]:
    m = Masker(MemoryStore(locale="en"), locale="en", use_ner=False)
    res = m.mask(text)
    return res.text, [text[s.start:s.end] for s in res.spans if s.kind == "PERSON"]


def test_spaced_and_closed_initials():
    out, persons = _run("From: G. H. K. Tullochard\nEstate of R.J. Pennefeather, deceased.\n/s/ D.M. Quillon\n")
    assert {"G. H. K. Tullochard", "R.J. Pennefeather", "D.M. Quillon"} <= set(persons)


def test_initials_before_a_hyphenated_and_a_common_surname():
    out, persons = _run('A letter addressed to "W.K. Ormsby-Vale" came. It was signed by J. Smith.\n')
    assert "W.K. Ormsby-Vale" in persons and "J. Smith" in persons


def test_middle_initial_with_an_unknown_given_name():
    out, persons = _run("Their counsel, Chibuzo K. Adaeze of Wrenfold Barrow LLP, replied.\n")
    assert "Chibuzo K. Adaeze" in persons


def test_headings_labels_and_citations_stay_readable():
    text = ("B. Respondeat superior\nD. DETRIMENT (s.47B ERA 1996)\nSee Schedule A. Thornbury Road is named there.\n"
            "Under Fed. R. Civ. P. 23 and N.Y. Lab. Law § 198 the court ruled.\n"
            "Coastline Ledger Law, P.A. Sarasota office.\n")
    out, persons = _run(text)
    assert not any(p in ("B. Respondeat", "D. DETRIMENT", "A. Thornbury", "R. Civ", "P.A. Sarasota") for p in persons)
    assert "Fed. R. Civ. P. 23" in out and "N.Y. Lab. Law § 198" in out
