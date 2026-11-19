"""v0.4.5 round 2, English person names, kind K01: initials of staff in file notes and time ledgers.

Rule (SRA and Law Society practice on attendance notes; LEDES / UTBMS time entries; business-letter reference
initials): a group of 2 to 4 capitals in a slot ("Attending:", "Present:", "Prepared by:", an action list under
"Action:", a ledger row "date | XX | task | hours", a sign-off "XX 03.02.26", a reference line "ABC/def") is a
person, also when the full name is not in the file; then its other uses in the text. A group that is also a common
abbreviation ("HR", "ET", "PM") spreads only where it reads as a person ("HR said", "HR and ET"), never after a
determiner ("the ET"). Invented data only.
"""
from __future__ import annotations

from ragbase_shield.engine import Masker, MemoryStore


def _run(texts: list[str], lang: str = "en") -> tuple[str, list[str]]:
    m = Masker(MemoryStore(locale=lang), locale=lang, use_ner=False)
    res = None
    for t in texts:
        res = m.mask(t)
    last = texts[-1]
    return res.text, [last[s.start:s.end] for s in res.spans if s.kind == "PERSON"]


def test_attending_slot_then_prose():
    note = ("ATTENDANCE NOTE\nAttending: QW (partner), BK (trainee)\nVenue: our office\n\n"
            "QW and BK met the client. QW said the claim is strong.\n")
    out, persons = _run([note])
    assert persons.count("QW") == 3 and persons.count("BK") == 2


def test_present_slot_with_semicolons_and_roles():
    note = "Present: TVR, MGL (photos); OSK\nOSK measured the room. MGL took 12 photos.\n"
    out, persons = _run([note])
    assert {"TVR", "MGL", "OSK"} <= set(persons) and persons.count("MGL") == 2


def test_action_list_under_a_heading():
    note = "Meeting closed 4 pm.\n\nAction points\n- DQ: chase the surveyor\n- FN: draft the reply by Friday\n"
    out, persons = _run([note])
    assert "DQ" in persons and "FN" in persons


def test_common_abbreviation_spreads_only_as_a_person():
    note = ("Attending: HR (partner), ET (trainee)\n\nHR explained the test. ET went through the form.\n"
            "The ET held a hearing in May. The HR team agreed.\n")
    out, persons = _run([note])
    assert persons.count("HR") == 2 and persons.count("ET") == 2
    assert "The ET held" in out and "The HR team" in out


def test_ledger_rows_with_pipes_and_amounts():
    ledger = ("Date | Fee earner | Work | Hours | Amount\n"
              "02/03/2026 | PM | Letters to banks | 1.5 | £300.00\n"
              "05/03/2026 | PM | Schedule of assets | 0.8 | £160.00\n")
    out, persons = _run([ledger])
    assert persons.count("PM") == 2


def test_signed_note_and_hours_per_person():
    note = "Advice given.\n\nGK 14/02/2026 (1.2 h, VL 1.2 h)\n"
    out, persons = _run([note])
    assert "GK" in persons and "VL" in persons


def test_rates_line():
    note = "Rates:   ZK $650; QOT $410; LMB $220\n"
    out, persons = _run([note])
    assert {"ZK", "QOT", "LMB"} <= set(persons)


def test_letter_reference_line_and_header_initials():
    letter = "Yours faithfully,\n\nOrla Vantreske\n\nOVK/mtp\nEncl.\n"
    out, persons = _run([letter])
    assert "OVK" in persons and "mtp" in persons
    mail = "From: qd <qd.ferrant@example.test>\nSubject: call\n\nplease call me.\n"
    out, persons = _run([mail])
    assert "qd" in persons


def test_signoff_initial_before_a_quoted_message():
    mail = "thanks, see you monday.\nT\n\n-----Original Message-----\nFrom: someone@example.test\n"
    out, persons = _run([mail])
    assert "T" in persons


def test_country_codes_and_groups_without_a_slot_stay_readable():
    note = ("Attending: UK (desk)\nThe UK court and the US court differ. UK said nothing.\n"
            "The VAT and CPR rules apply. NB the deadline. FYI only.\n")
    out, persons = _run([note])
    assert persons.count("UK") == 1
    assert "The VAT and CPR rules apply" in out and "NB the deadline" in out


def test_headings_and_codes_are_not_slots():
    text = ("SCHEDULE OF ASSETS\nItem | Value\nVAT | £200\n\nThe CPR applies. Section AB of the plan.\n"
            "Present value: 3,000\n")
    out, persons = _run([text])
    assert not persons
