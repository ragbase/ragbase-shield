"""v0.4.5 round 2, English person names, kind K02: short, informal and lower-case names.

Rules: once a full name is in the text, its given name used alone is that person, also in lower case inside an
informal message; a first name that is also an English word ("Rusty", "Hazel") is a name inside a sentence after a
verb of address ("told Rusty") or as the subject after a comma (", Rusty is"); a lower-case first name followed by a
word that is no English word is a full name in a chat; in a "Subject:" line "Surname / Surname" or "Surname/Surname",
the other side of a known person is a person. Invented data only.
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
    # the file knows the full given name; this text writes a short form with the surname, then the short form alone
    texts = ["The landlord, Mr Zbigniew Tarrant, served the notice.\n",
             "Copy to: Zbyszek Tarrant (landlord).\nZbyszek wants a reply. Zbyszek will call.\n\n"
             "hi. then zbyszek rang again.\n"]
    out, persons = _run(texts)
    assert persons.count("Zbyszek") == 2 and "zbyszek" in persons


def test_common_word_first_name_after_a_verb_of_address():
    out, persons = _run(["hey wren, quick one. the agent rang Rusty about the keys, "
                         "my number is 555-0142, Rusty is on 555-0143.\n"])
    assert persons.count("Rusty") == 2


def test_known_first_name_after_tell_outside_a_chat():
    out, persons = _run(["We act for Ms Hazel Ormerley.", "Noted.\nPlease ask hazel to sign the form.\n"])
    assert "hazel" in persons


def test_lower_case_full_name_in_a_chat():
    out, persons = _run(["hi all - dave kettlewick from the depot has the van keys.\n"])
    assert "dave kettlewick" in persons


def test_subject_line_pairs_with_and_without_spaces():
    out, persons = _run(["Subject: Brennock / Halloway-Stirk - contact arrangements\n\nWe act for Mrs Una Brennock.\n"])
    assert "Halloway-Stirk" in persons
    out2, persons2 = _run(["Subject: RE: FW: Wolstenholme/Tarrant\n\nWe act for Mr Ewan Tarrant.\n"])
    assert "Wolstenholme" in persons2


def test_ordinary_words_stay_readable():
    out, persons = _run(["We act for Ms Hazel Ormerley.",
                         "The hazel hedge was cut. It was a rusty gate. Hope this helps. "
                         "Subject: Lettings / Accounts - rota\nthe dave system is down.\n"])
    assert not persons
