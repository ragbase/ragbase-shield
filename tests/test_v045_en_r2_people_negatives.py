"""v0.4.5 round 2, English person names: ordinary legal and business text that the people rules must leave readable.

Each case is a shape the staff, rank, dotted-initial or eponym rules could misread: public bodies and departments in
a "From:" or "cc:" slot, placeholders, compliance terms in an action list, the payment type codes of a bank statement
(Form E disclosure), CPR and FPR hearing names, currency and time zone codes, memo words before a quoted message,
courts written with district letters (The Bluebook, T1 and T7), a party whose surname is also a legal eponym, and a
long e-mail header with no "@" (speed). Invented data only.
"""
from __future__ import annotations

import time

from ragbase_shield.engine import Masker, MemoryStore
from ragbase_shield.engine import en_people as enp
from ragbase_shield.engine import en_people_r2 as enr2
from ragbase_shield.engine import locale as lc


def _run(text: str) -> tuple[str, list[str]]:
    m = Masker(MemoryStore(locale="en"), locale="en", use_ner=False)
    res = m.mask(text)
    return res.text, [text[s.start:s.end] for s in res.spans if s.kind == "PERSON"]


def test_bodies_departments_and_placeholders_in_slots():
    text = ("From: HMRC\nPrepared by: CPS\ncc: HR\nFrom: IT\nOwner: TBC\nAssigned to: TBD\nAction by: ALL\n\n"
            "IT will reset the password. HMRC wrote again.\n")
    out, persons = _run(text)
    assert not persons
    assert out == text


def test_compliance_terms_in_an_action_list_do_not_spread():
    text = ("Action points\n- NB: the file is closed\n- KYC: refresh the checks\n- SDLT: pay the return\n"
            "- VAT: confirm the rate\n- NDA: sign before the call\n\nKYC is the firm's duty. SDLT is payable now.\n")
    out, persons = _run(text)
    assert not persons
    assert out == text


def test_bank_statement_rows_are_no_time_ledger():
    text = ("Date        Type   Description        Amount\n"
            "02/05/2026  DD     Water company      £38.00\n"
            "03/05/2026  SO     Rent               £750.00\n"
            "04/05/2026  ATM    Cash               £40.00\n"
            "05/05/2026 | CR | Wages | £1,875.00\n"
            "06/05/2026 | DR | Card | £12.40\n")
    out, persons = _run(text)
    assert not persons


def test_hearing_names_and_time_estimates_stay_readable():
    text = ("Hearings listed:\nCMC 14/09/2026 (remote)\nPTR 02/11/2026\nTime estimate: FDR 3 hours\n\n"
            "CMC costs were reserved.\n")
    out, persons = _run(text)
    assert not persons
    assert "CMC costs were reserved." in out


def test_codes_before_hours_or_dates_are_no_staff():
    text = "Delivery: UK 48 hours, EST 6 hours ahead.\nDOB 05/06/1983\nRates: USD $380/hr\n"
    out, persons = _run(text)
    assert not persons


def test_memo_words_before_a_quoted_message():
    for word in ("OK", "BR", "NB", "PS", "FYI"):
        text = "noted, thanks\n%s\n\n-----Original Message-----\nFrom: a@example.test\n" % word
        out, persons = _run(text)
        assert word not in persons


def test_courts_with_district_letters_stay_readable():
    text = ("Under the D.C. Circuit's ruling and the N.D. Ill. local rules, the claim moved to the DC Circuit. "
            "C.D. Cal. and M.D. Pa. orders were cited. DC Comics and PC World were named.\n")
    out, persons = _run(text)
    assert not persons
    assert out == text


def test_party_named_like_a_weak_eponym_is_still_masked():
    text = ("We act for Mrs Rhoda Denton. The Denton claim settled in June. Denton evidence was served.\n"
            "Our client Mr Ivor Terry signed. The Terry settlement is final.\n")
    out, persons = _run(text)
    assert "Denton claim" not in out and "Denton evidence" not in out and "Terry settlement" not in out


def test_long_header_line_without_at_is_linear():
    b = lc.bundle("en")
    text = "From: qv <" + "q" * 200_000
    t0 = time.perf_counter()
    enr2.staff_initials(text, lambda g: enp._abbrev(g, b))
    assert time.perf_counter() - t0 < 1.0
