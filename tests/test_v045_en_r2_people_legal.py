"""v0.4.5 round 2, English legal text that is not a person (L3).

Rules: Scottish term and quarter days (Term and Quarter Days (Scotland) Act 1990) and the English quarter days, the
law terms ("Hilary Term"), and the eponyms of legal glossaries ("Calderbank offer", "Mareva injunction", "Anton
Piller order", "Tomlin order", "Stowers demand", "Polkey reduction") stay readable; a title or a given name before
them makes them a person again. A noun of legal documents ("Codicil") is never a given name, and a table column gap
never joins two cells into one name. Invented data only.
"""
from __future__ import annotations

from ragbase_shield.engine import Masker, MemoryStore


def _run(texts: list[str]) -> tuple[str, list[str]]:
    m = Masker(MemoryStore(locale="en"), locale="en", use_ner=False)
    res = None
    for t in texts:
        res = m.mask(t)
    last = texts[-1]
    return res.text, [last[s.start:s.end] for s in res.spans if s.kind == "PERSON"]


def test_term_days_and_eponyms_stay_readable():
    text = ("Rent is due at Candlemas, Whitsunday, Lammas and Martinmas, and in England at Lady Day and Michaelmas. "
            "A Calderbank offer, a Mareva injunction, an Anton Piller order, a Tomlin order, a Stowers demand and a "
            "Polkey reduction were discussed in Hilary Term.\n")
    out, persons = _run([text])
    assert out == text


def test_person_of_the_same_name_is_still_masked():
    out, persons = _run(["Mr Polkey and Dr Calderbank attended. Grace Tomlin signed.\n"])
    assert "Polkey" in persons and "Calderbank" in persons and "Grace Tomlin" in persons


def test_codicil_in_a_table_next_to_a_known_surname():
    texts = ["Executor   Mr Desmond Quarrie\n",
             "Witnesses to Codicil     Quarrie; Lorcan Dunleavy\nThe Codicil was signed. The Codicil is valid.\n"]
    out, persons = _run(texts)
    assert "The Codicil was signed. The Codicil is valid." in out
    assert not any("Codicil" in p for p in persons)
