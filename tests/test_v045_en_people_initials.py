"""v0.4.5, English person names, kind (a): the initials of a person already known in the dossier.

Rule (``engine/en_people.initials_mentions``): two to four capitals are a known person's initials only when they
match exactly one known person of the dossier AND stand in an initials context: after a label of a law-firm record
("Fee earner:", "Author:", "Supervisor:", "Requested by:", "Timekeeper:"), in a time or billing line (a date before,
hours or a rate after), declared in brackets after a name, or as in the shared initials rule. In one text, a group
seen once in such a context is that person in the rest of the text, unless it is a common English abbreviation
("US", "UK", "HR", "KC"...). Invented data only. French text never reaches this code.
"""
from __future__ import annotations

from ragbase_shield.engine import Masker, MemoryStore

INTRO = ("From: Wilhelmina Tremayne <w.tremayne@brackwell.example>\nTo: Odhran Pellett <o.pellett@pellett.example>\n"
         "Subject: Bundle\n\nDear Odhran,\n\nThe bundle is attached.\n\nKind regards,\nWilhelmina Tremayne\n")


def _run(texts: list[str], lang: str = "en") -> tuple[str, list[str]]:
    m = Masker(MemoryStore(locale=lang), locale=lang, use_ner=False)
    res = None
    for t in texts:
        res = m.mask(t)
    last = texts[-1]
    return res.text, [last[s.start:s.end] for s in res.spans if s.kind == "PERSON"]


def test_initials_after_a_fee_earner_label():
    note = "ATTENDANCE NOTE\nFee earner: WT    Attending: client by telephone\nWT advised the client on costs.\n"
    out, persons = _run([INTRO, note])
    assert "Fee earner: WT" not in out
    assert persons.count("WT") == 2  # the label, then the same group later in the note


def test_initials_in_time_and_billing_lines():
    bill = ("Statement of account\n12/10/2026  WT   0.4   £120.00  Telephone attendance on client\n"
            "13/10/2026  WT   1.2   £360.00  Drafting\nWilhelmina Tremayne (WT), Partner   1.6 h\n")
    out, persons = _run([INTRO, bill])
    assert persons.count("WT") == 3
    assert "WT" not in out


def test_initials_after_an_approved_by_label_and_a_rates_label():
    intake = ("Instructions received from the client on 4 March.\nApproved by -> WT & Odhran Pellett\n"
              "Hourly rates: WT £395, paralegal £150\n")
    out, persons = _run([INTRO, intake])
    assert persons.count("WT") == 2


def test_initials_at_the_start_of_a_time_line():
    note = "Call with the client about the hearing date. Engaged 18 minutes.\n\nWT\t05/03/2026\n"
    out, persons = _run([INTRO, note])
    assert "WT" in persons


def test_unknown_initials_stay_readable():
    # v0.4.5 round 2 (K01): initials in a staff slot ("Fee earner: ZW") are a person even when unknown, so this
    # test now puts the unknown group outside any staff place
    note = "Box ZW    Attending: client\nZW explained the order.\n"
    out, persons = _run([INTRO, note])
    assert "ZW" in out and "ZW" not in persons


def test_initials_without_any_context_stay_readable():
    text = "The WT figures for the quarter were published on Monday, and the index rose."
    out, persons = _run([INTRO, text])
    assert "WT" not in persons


def test_common_abbreviation_is_never_propagated():
    intro = INTRO.replace("Wilhelmina Tremayne", "Una Kemble")
    note = ("Fee earner: UK\nThe UK pension and the US plan were discussed. UK sent the letter.\n"
            "Under UK law the claim is in time.\n")
    out, persons = _run([intro, note])
    assert persons.count("UK") == 1  # only the labelled one
    assert "The UK pension" in out and "Under UK law" in out


def test_heading_in_capitals_is_not_propagated():
    note = "Fee earner: WT\nWT REPORT TO THE BOARD\nWT will send the report.\n"
    out, persons = _run([INTRO, note])
    assert "WT REPORT TO THE BOARD" in out
    assert persons.count("WT") == 2


def test_two_known_people_with_the_same_initials_are_not_guessed():
    intro2 = INTRO + "\nCc: Wanda Tolland <w.t@brackwell.example>\nWanda Tolland will attend.\n"
    note = "Fee earner: WT\nWT advised.\n"
    m = Masker(MemoryStore(locale="en"), locale="en", use_ner=False)
    m.mask(intro2)
    res = m.mask(note)
    known = {e.code for e in m.store.all() if e.value in ("Wilhelmina Tremayne", "Wanda Tolland")}
    code = res.text.split("Fee earner: ")[1].split("\n")[0]
    assert len(known) == 2 and code not in known and code != "WT"  # masked with its own code, never guessed
    assert "WT advised" in res.text  # an ambiguous group is not spread over the text


def test_typing_error_in_a_surname_is_the_same_person():
    # a second sighting with one letter wrong ("Tremaine") is the same person (the masker's typo rule)
    intro2 = INTRO + "\nWilhelmina Tremaine sent the file.\n"
    note = "Fee earner: WT\n"
    out, persons = _run([intro2, note])
    assert "WT" in persons


def test_french_text_never_reaches_the_english_initials(monkeypatch):
    from ragbase_shield.engine import en_people as enp

    def boom(*a, **k):
        raise AssertionError("English-only code called on French text")

    monkeypatch.setattr(enp, "initials_mentions", boom)
    monkeypatch.setattr(enp, "lowercase_mentions", boom)
    monkeypatch.setattr(enp, "names_before_surname", boom)
    fr = ["Maître Wassila Trébaol représente la société. Rédacteur : WT.",
          "Note d'audience. Rédacteur : WT. Mme Wassila Trébaol a plaidé le 12/10/2026, WT 0,4 h."]
    out, _persons = _run(fr, lang="fr")
    assert out
