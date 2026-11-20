"""v0.4.5 round 2, English person names, kind K01: initials of staff in file notes, minutes and time ledgers.

Rule (SRA and Law Society practice on attendance notes and file records; minutes conventions; LEDES 1998B time
entries; business-letter reference initials): a group of 2 to 4 capitals in a staff place is a person, also when the
full name is not in the file; then its other uses in the text. Staff places: a slot ("Attending", "Those present",
"Apologies", "Prepared / Reviewed / Approved by", "Fee earner", "Supervising partner", "Matter handler",
"Timekeeper"), with a colon, ":-", " - " or no sign after "by", values on the same line or one per line under it;
an action list ("Action items", "Next steps"); a ledger row under a timekeeper column or a time ledger heading; a
note signed on its last line; hours per person in brackets or on a "Time:" line; a reference line "ABC/def". A common
abbreviation ("HR", "PM") spreads only where it reads as a person, never after a determiner. Invented data only.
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


def test_attendance_slot_with_roles_then_prose():
    note = ("MEETING NOTE\nIn attendance: WQB (associate); FLX (paralegal)\nPlace: by video\n\n"
            "WQB and FLX spoke to the client. WQB said the lease is clear.\n")
    out, persons = _run([note])
    assert persons.count("WQB") == 3 and persons.count("FLX") == 2


def test_one_item_per_line_under_an_empty_slot():
    note = "Those present:\n  GDT (partner)\n  KMW (trainee)\n\nGDT opened the meeting.\n"
    out, persons = _run([note])
    assert persons.count("GDT") == 2 and "KMW" in persons


def test_slot_separators_and_by_without_a_colon():
    note = ("Present:- ZRB, OQT\nIn attendance - VHN and LWF\nDrafted by BKY, 9 June 2026\n\n"
            "ZRB explained the timetable and BKY sent it.\n")
    out, persons = _run([note])
    assert {"ZRB", "OQT", "VHN", "LWF", "BKY"} <= set(persons)
    assert persons.count("BKY") == 2


def test_more_person_slots():
    note = ("Supervising partner: HQD\nMatter handler: TNV\nReviewed by: PXA on 4 May 2026\nApproved by: CJF\n"
            "Timekeeper: RMZ    Hours: 1.6\nFee earner: WKD   Rate: £240\n")
    out, persons = _run([note])
    assert {"HQD", "TNV", "PXA", "CJF", "RMZ", "WKD"} <= set(persons)


def test_action_items_numbered_and_joined_by_and():
    note = ("Agreed actions:\n1. QLT to send the draft deed by Monday.\n2. NVB and DOK to review the plan.\n"
            "(c) SWX - chase the surveyor\n")
    out, persons = _run([note])
    assert {"QLT", "NVB", "DOK", "SWX"} <= set(persons)


def test_ledger_under_a_timekeeper_header_with_other_date_forms():
    ledger = ("Date         Tkpr   Hours   Narrative\n"
              "07-Apr-2026  JHV    0.7     Read the replies to enquiries\n"
              "2026-04-08   JHV    1.2     Draft the report on title\n"
              "20260409     YTM    0.3     Call with the agent\n")
    out, persons = _run([ledger])
    assert persons.count("JHV") == 2 and "YTM" in persons


def test_ledger_under_a_time_ledger_heading():
    ledger = "Work in progress\n19/05/2026  PM  Search results reviewed  0.4\n20/05/2026  PM  Report to client  1.0\n"
    out, persons = _run([ledger])
    assert persons.count("PM") == 2


def test_common_abbreviation_in_a_person_slot_spreads_only_as_a_person():
    note = ("Attending: PM (senior associate), IT (trainee)\n\nPM explained the options. IT went through the lease.\n"
            "The IT team moved the files at 3 PM.\n")
    out, persons = _run([note])
    assert persons.count("PM") == 2 and persons.count("IT") == 2
    assert "The IT team moved the files at 3 PM." in out


def test_signed_last_line_and_hours_per_person():
    note = "Client told the position.\n\nJWQ 21.03.2026 (2.5 h, ROV 2.5 h)\n"
    out, persons = _run([note])
    assert "JWQ" in persons and "ROV" in persons
    note2 = "Site visit done.\nTime spent: DLK 0.5 h, MFE 0.5 h\n"
    out2, persons2 = _run([note2])
    assert "DLK" in persons2 and "MFE" in persons2


def test_letter_reference_line_and_header_initials():
    letter = "Yours sincerely,\n\nHelga Brennock\n\nHBK/rsw\nEnc.\n"
    out, persons = _run([letter])
    assert "HBK" in persons and "rsw" in persons
    letter2 = "Our ref: TWQ/mbn\nYour ref: none\n\nDear Madam,\nTWQ will call you.\n"
    out2, persons2 = _run([letter2])
    assert persons2.count("TWQ") == 2 and "mbn" in persons2
    mail = "From: zk <zk.tarrant@example.test>\nSubject: keys\n\nleft them at reception.\n"
    out3, persons3 = _run([mail])
    assert "zk" in persons3


def test_signoff_initial_before_a_quoted_message():
    mail = "ok will do, call me later.\nW\n\nOn Tue, 3 Mar 2026, someone wrote:\n> see attached\n"
    out, persons = _run([mail])
    assert "W" in persons


def test_country_codes_never_spread_and_groups_without_a_place_stay_readable():
    note = ("Attending: QDV (partner)\nThe UK court and the US court differ.\n"
            "The VAT and CPR rules apply. NB the deadline. FYI only.\n")
    out, persons = _run([note])
    assert persons == ["QDV"]
    assert "The UK court and the US court differ." in out
    assert "The VAT and CPR rules apply. NB the deadline. FYI only." in out
