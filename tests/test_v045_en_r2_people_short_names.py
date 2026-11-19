"""v0.4.5 round 2, English person names, kind K02: short, informal and lower-case names.

Rules: once a full name is in the text, its given name used alone is that person, also in lower case inside an
informal message; a first name that is also an English word ("Sunny", "Grace") is a name inside a sentence after a
verb of address ("told Sunny", "please tell grace") or as the subject after a comma (", Sunny is"); a lower-case
first name followed by a word that is no English word is a full name in a chat ("bill vantreske from accounts"); in a
"Subject:" line "Surname / Surname", the other side of a known person is a person. Invented data only.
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


def test_short_given_name_of_a_known_person_used_alone():
    # the dossier knows the full given name; this text writes a short form with the surname, then the short form alone
    texts = ["Our manager, Ms Agnieszka Wrozlewska, reported the leak.\n",
             "Present: Aga Wrozlewska (manager).\nAga says it leaks. Aga will sign.\n\nhi. also aga says it is wet.\n"]
    out, persons = _run(texts)
    assert persons.count("Aga") == 2 and "aga" in persons


def test_common_word_first_name_after_a_verb_of_address():
    out, persons = _run(["hi quill sorry late email. the neighbour told Sunny we have to move the car, "
                         "my cell is 555-0100, Sunny is 555-0101.\n"])
    assert persons.count("Sunny") == 2


def test_known_first_name_after_tell_outside_a_chat():
    out, persons = _run(["We act for Ms Grace Pellowe.", "Thanks for the update.\nPlease tell grace i never agreed.\n"])
    assert "grace" in persons


def test_lower_case_full_name_in_a_chat():
    out, persons = _run(["hi jonah - here again. bill vantreske from accounts called me.\n"])
    assert "bill vantreske" in persons


def test_subject_line_pair():
    out, persons = _run(["Subject: Pellowe / Okonjo-Vantreske - holiday arrangements\n\nWe act for Mrs Imelda Pellowe.\n"])
    assert "Okonjo-Vantreske" in persons


def test_ordinary_words_stay_readable():
    out, persons = _run(["We act for Ms Grace Pellowe.",
                         "The grace period ends in May. It was a sunny day. Hope this helps. "
                         "Subject: Sales / Marketing - plan\nthe bill payment is due.\n"])
    assert not persons
