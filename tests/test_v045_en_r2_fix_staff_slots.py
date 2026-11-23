"""v0.4.5 round 2 repair (reviews "leaks" S2 and S3, "general_speed_diff" S2): staff initials in a staff slot.

A slot value may end with a full stop, a semicolon or a role in brackets; a slot may start a sentence or follow
"/" or ";" on the line; the labels are the staff roles of a law firm (SRA and CILEx titles: partner, solicitor,
associate, paralegal, trainee, counsel, secretary, clerk; US: attorney, atty) and the record verbs of a file
("prepared by", "checked", "opened by", "intake by", "entered by", "instructed by", "run by", "originator").
Initials of a "Mc" or "O'" surname keep their mixed case ("FMcA"). A value that is no person (a placeholder, a
currency, a status code) stays readable. Invented data only.
"""
from __future__ import annotations

import pytest

from ragbase_shield.engine import Masker, MemoryStore


def _mask(text: str, locale: str = "en") -> str:
    return Masker(MemoryStore(locale=locale), locale=locale, use_ner=False).mask(text).text


@pytest.mark.parametrize("text, groups", [
    ("Fee earner: ZW\n", ["ZW"]),
    ("Fee earner: ZW.\n", ["ZW"]),
    ("Fee earner: ZW (partner).\n", ["ZW"]),
    ("File note\nChecked by QJT.\n", ["QJT"]),
    ("Prepared by: SNB. Checked: DQC.\n", ["SNB", "DQC"]),
    ("Intake by: KLD\n", ["KLD"]),
    ("Originator: TRH / Handler: JJV\n", ["TRH", "JJV"]),
    ("Responsible attorney: FMcA.\n", ["FMcA"]),
    ("Billing attorney: JO'B\n", ["JO'B"]),
    ("His account is with the bank. Fee earner: ZW\n", ["ZW"]),
    ("File opened by SNB\n", ["SNB"]),
    ("Matter run by KLD\n", ["KLD"]),
    ("Matter partner - ZW; Assistant - QJ\n", ["ZW", "QJ"]),
    ("Solicitor: ZKW\nAssociate: QJT\nParalegal: RBN\nTrainee: HXD\nCounsel: LPV\nSecretary: MNC\nClerk: VTR\n"
     "Assistant: WQK\nLawyer: YHB\nCaseworker: XJD\nConducting solicitor: PLK\nAtty: GHT\nEntered by: DSN\n"
     "Instructed by: FWM\nPartner: BVC\n",
     ["ZKW", "QJT", "RBN", "HXD", "LPV", "MNC", "VTR", "WQK", "YHB", "XJD", "PLK", "GHT", "DSN", "FWM", "BVC"]),
    ("Attendance note. Attending: ZW, QJT.\n", ["ZW", "QJT"]),
])
def test_initials_in_a_staff_slot_are_masked(text, groups):
    out = _mask(text)
    for g in groups:
        assert g not in out, (g, out)


@pytest.mark.parametrize("text", [
    "Status: TBC\nResult: OK\nCurrency: GBP\nCounsel: TBC\nPartner: TBA\nClerk: NA\n",
    "The Partner: a person who holds shares.\n",
    "Counsel: see the note of 4 May.\n",
    "The fee was paid by BACS. Checked the file.\n",
    "Solicitor: HMRC\n",
])
def test_values_that_are_no_person_stay_readable(text):
    assert _mask(text) == text


def test_initials_of_a_slot_keep_one_code_in_the_next_document_of_the_folder():
    m = Masker(MemoryStore(locale="en"), locale="en", use_ner=False)
    a = m.mask("Fee earner: ZW\nMs Zenobia Whitlock has conduct of the file.\n").text
    b = m.mask("Attendance note. Attending: ZW, Mr Ansgar Thistlewood.\n").text
    assert "ZW" not in a and "ZW" not in b
    code_a = a.split("Fee earner: ")[1].split("\n")[0]
    code_b = b.split("Attending: ")[1].split(",")[0]
    assert code_a == code_b, (a, b)


def test_french_slot_lines_are_unchanged():
    text = "Associé : ZW.\nSuivi par : QJT\nAvocat : TRH\n"
    assert _mask(text, "fr") == Masker(MemoryStore(locale="fr"), locale="fr", use_ner=False).mask(text).text
