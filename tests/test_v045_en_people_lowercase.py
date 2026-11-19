"""v0.4.5, English person names, kind (b): the first name of a known person typed in lower case.

Rule (``engine/en_people.lowercase_mentions``): in an informal part of an English text (a paragraph whose first
line starts in lower case, a "Subject:" line in lower case) or as the display name of an e-mail header, the first
name (3+ letters) of exactly one known person, or a diminutive of the nickname table, is that person. A first name
that is also an English word ("hope", "grant") must read as a name there (the chat rule of the masker refuses
"no hope", "we grant", "grant the extension"); a function word ("will", "may") never counts. Formal paragraphs keep the
old rule. Invented data only.
"""
from __future__ import annotations

from ragbase_shield.engine import Masker, MemoryStore

FORMAL = ("From: Wilhelmina Quenby <w.quenby@brackwell.example>\nTo: Fergal Pellow <m.pellow@pellow.example>\n"
          "Subject: Hearing bundle\n\nDear Mr Pellow,\n\nThe respondent, Mr Ivo Danberry, will attend with his "
          "mother, Mrs Hope Danberry.\n\nKind regards,\nWilhelmina Quenby\n")

THREAD = ("From: Wilhelmina Quenby <w.quenby@brackwell.example>\nSent: 3 November 2026 09:12\n"
          "To: Fergal Pellow <m.pellow@pellow.example>\nSubject: RE: Hearing bundle\n\nDear Mr Pellow,\n\n"
          "Please see the message from our client below. The hearing remains listed for 12 November.\n\n"
          "Yours sincerely,\nWilhelmina Quenby\n\n-----Original Message-----\n"
          "From: fergal <fergal.p@mailbox.example>\nSent: 2 November 2026 22:40\n"
          "To: Wilhelmina Quenby <w.quenby@brackwell.example>\nSubject: wilhelmina - date\n\n"
          "hi wilhelmina, sorry its late. hope is not well again and i'm worried about the travel.\n"
          "can we move the date? fergal\n")


def _run(texts: list[str]) -> tuple[str, list[str]]:
    m = Masker(MemoryStore(locale="en"), locale="en", use_ner=False)
    res = None
    for t in texts:
        res = m.mask(t)
    last = texts[-1]
    return res.text, [last[s.start:s.end] for s in res.spans if s.kind == "PERSON"]


def test_lower_case_first_names_in_an_informal_message():
    out, persons = _run([FORMAL, THREAD])
    assert "hi wilhelmina" not in out
    assert "hope is not well" not in out
    assert "date? fergal" not in out
    assert persons.count("wilhelmina") >= 2  # the subject line and the greeting


def test_display_name_of_an_email_header():
    out, persons = _run([FORMAL, THREAD])
    assert "From: fergal <" not in out


def test_formal_paragraph_keeps_common_words():
    text = ("Dear Mr Pellow,\n\nWe hope the court will grant the extension, and there is still hope of a "
            "settlement.\n\nYours sincerely,\nWilhelmina Quenby\n")
    out, persons = _run([FORMAL, text])
    assert "We hope the court will grant the extension" in out and "still hope of" in out


def test_informal_message_keeps_common_words_used_as_words():
    intro = FORMAL + "\nMr Grant Ellery will also attend.\n"
    text = ("hi wilhelmina, there is no hope of a deal and we grant the request tomorrow. will you call?\n"
            "grant the extension please\n")
    out, persons = _run([intro, text])
    assert "no hope of" in out and "we grant the request" in out and "will you call" in out
    assert "grant the extension" in out
    assert "wilhelmina" not in out


def test_two_known_people_with_one_first_name_are_not_guessed():
    m = Masker(MemoryStore(locale="en"), locale="en", use_ner=False)
    m.mask(FORMAL + "\nMr Fergal Tolland also wrote.\n")
    text = ("Dear Mr Pellow,\n\nPlease see the note below.\n\nYours sincerely,\nWilhelmina Quenby\n\n"
            "hi wilhelmina, fergal rang about the date\n")
    res = m.mask(text)
    assert "fergal rang" not in res.text
    known = {e.code for e in m.store.all() if e.value in ("Fergal Pellow", "Fergal Tolland")}
    code = res.text.split("hi ")[1].split(", ")[1].split(" rang")[0]
    assert len(known) == 2 and code not in known  # its own code, never one of the two people


def test_unknown_lower_case_name_stays_readable():
    text = "hi wilhelmina, gwendolyn rang about the date\n"
    out, persons = _run([FORMAL, text])
    assert "gwendolyn rang" in out
