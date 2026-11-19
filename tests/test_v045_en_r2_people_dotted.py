"""v0.4.5 round 2, English person names, kind K04: dotted initials before a surname and a middle initial.

Rule (English name order: initials then surname, "J. R. Smith"; a middle initial between given name and surname;
lower-case surname particles "van", "de", "von"): one to three capitals with dots, with or without spaces, before a
surname-shaped word are part of the person; a given name, a middle initial and a surname are a person even when the
lexicon does not know the given name. Not a lettered heading ("C. Remedies"), a label ("Schedule A."), a legal form
after a company (", P.C."), the abbreviations of a citation ("Fed. R. Civ. P. 23") or a court ("the D.C. Circuit",
"E.D. Tex."). English only (French writes "J.-P. Martin"). Invented data only.
"""
from __future__ import annotations

from ragbase_shield.engine import Masker, MemoryStore
from ragbase_shield.engine import en_people_r2 as enr2
from ragbase_shield.engine import locale as lc


def _run(text: str) -> tuple[str, list[str]]:
    m = Masker(MemoryStore(locale="en"), locale="en", use_ner=False)
    res = m.mask(text)
    return res.text, [text[s.start:s.end] for s in res.spans if s.kind == "PERSON"]


def test_spaced_and_closed_initials():
    out, persons = _run("Report by T. W. H. Brennock\nIn the estate of K.L. Wolstenholme, deceased.\n/s/ V.R. Fairweather\n")
    assert {"T. W. H. Brennock", "K.L. Wolstenholme", "V.R. Fairweather"} <= set(persons)


def test_initials_before_a_hyphenated_a_common_and_a_particle_surname():
    out, persons = _run('A card from "R.T. Halloway-Stirk" arrived. It was signed by M. Fletcher. '
                        "The tenant, J.P. van Oosterwyk, left.\n")
    assert "R.T. Halloway-Stirk" in persons and "M. Fletcher" in persons and "J.P. van Oosterwyk" in persons


def test_middle_initial_with_an_unknown_given_name():
    out, persons = _run("Their counsel, Chukwunonso V. Tarrant of Hollins Ward LLP, replied.\n")
    assert "Chukwunonso V. Tarrant" in persons


def test_first_names_spelled_like_a_document_noun_stay_given_names():
    # every first name of the lexicon that is also a noun of legal documents is still a given name for the rules
    b = lc.bundle("en")
    both = sorted(enr2.LEGAL_DOC_NOUNS & b.all_first_names)
    assert both
    for low in both:
        word = low.capitalize()
        assert enr2._given_like(word, b)
        assert enr2._person_value([word, "Ellingworth"], b, one_word_ok=False)


def test_headings_labels_citations_and_courts_stay_readable():
    text = ("C. Remedies sought\nE. QUANTUM (s.12 ABC Act 2004)\nSee Schedule D. Hillcrest Lane is named there.\n"
            "Under Fed. R. Civ. P. 23 and N.Y. Gen. Bus. Law § 349 the court ruled.\n"
            "Hollins Ward, P.C. Denver office.\nThe E.D. Tex. rules and the D.C. Circuit's view differ.\n")
    out, persons = _run(text)
    assert not any(p in ("C. Remedies", "E. QUANTUM", "D. Hillcrest", "R. Civ", "P.C. Denver", "D. Tex",
                         "D.C. Circuit") for p in persons)
    assert "Fed. R. Civ. P. 23" in out and "E.D. Tex. rules" in out and "D.C. Circuit's view" in out
