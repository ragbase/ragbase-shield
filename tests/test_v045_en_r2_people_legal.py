"""v0.4.5 round 2, English legal text that is not a person (L3).

Rules: Scottish term and quarter days (Term and Quarter Days (Scotland) Act 1990) and the English quarter days, the
law terms ("Hilary Term"), and the eponyms of legal glossaries (``lexicon/en_legal_eponyms.txt``: one line per
eponym with the decision that gave the name) stay readable. A strong eponym ("Calderbank", "Bolam") is readable
alone; a weak eponym, also an ordinary surname ("Tomlin", "Miranda", "Mesher"), only before the head nouns of its
own glossary entry ("Tomlin order", "Miranda warning"), and never when the file names a person of that name. A title
or a given name before them makes them a person again. A noun of legal documents is never a given name, and a
table column gap never joins two cells into one name. Invented data only.
"""
from __future__ import annotations

from ragbase_shield.engine import Masker, MemoryStore
from ragbase_shield.engine import en_people_r2 as enr2


def _run(texts: list[str]) -> tuple[str, list[str]]:
    m = Masker(MemoryStore(locale="en"), locale="en", use_ner=False)
    res = None
    for t in texts:
        res = m.mask(t)
    last = texts[-1]
    return res.text, [last[s.start:s.end] for s in res.spans if s.kind == "PERSON"]


def test_term_days_and_eponyms_stay_readable():
    text = ("Feu duty falls at Whitsunday and Martinmas, and rent in England at Lady Day. A Calderbank letter, a "
            "Norwich Pharmacal order, a Tomlin order, a Mesher order, a Stowers demand, an Anders brief and a "
            "Garrity warning were listed in Trinity Term.\n")
    out, persons = _run([text])
    assert out == text


def test_glossary_file_gives_heads_per_eponym():
    strong, weak = enr2._eponyms()
    assert "Calderbank" in strong and "Daubert" in strong
    assert "order" in weak["Tomlin"] and "claim" not in weak["Tomlin"]
    assert "claim" not in weak["Mitchell"] and "settlement" not in weak["Henderson"]


def test_person_of_the_same_name_is_still_masked():
    out, persons = _run(["Mr Daubert and Dr Polkey attended. Hester Tomlin signed.\n"])
    assert "Daubert" in persons and "Polkey" in persons and "Hester Tomlin" in persons


def test_party_named_like_a_weak_eponym_before_a_generic_noun():
    out, persons = _run(["We act for Mr Orrin Sandoval. The Sandoval claim and the Sandoval application were filed.\n"])
    assert "Sandoval claim" not in out and "Sandoval application" not in out


def test_document_noun_in_a_table_next_to_a_known_surname():
    texts = ["Executor   Mrs Petra Ellingworth\n",
             "Deponents to Affidavit     Ellingworth; Ansel Varga\nThe Affidavit was sworn. The Affidavit is filed.\n"]
    out, persons = _run(texts)
    assert "The Affidavit was sworn. The Affidavit is filed." in out
    assert not any("Affidavit" in p for p in persons)
