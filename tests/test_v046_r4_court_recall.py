"""Invented-example unit tests for the 0.4.6 round 4 English court-text recall rules (Track 3)."""
from __future__ import annotations

from ragbase_shield.engine import Masker, MemoryStore


def _mask(text: str) -> str:
    return Masker(MemoryStore(locale="en"), locale="en", use_ner=False).mask(text).text


def test_t3_pdf_private_use_space_in_person_name():
    text = "The bench included Mr\uf020L.\uf020Brannwick and Mr M.\uf020Pendleton.\n"
    out = _mask(text)
    assert "Brannwick" not in out
    assert "Pendleton" not in out


def test_t3_local_prisons_and_constabularies_masked_national_bodies_clear():
    text = (
        "He is currently detained in HMP Thornbury and previously at HM Prison Ashgate.\n"
        "The applicant was held at Kars F-type Prison and interviewed by Northshire County Constabulary.\n"
        "He also completed a course at Bridport Probation Service.\n"
        "HM Prison and Probation Service and the High Court are national bodies.\n"
    )
    out = _mask(text)
    assert "Thornbury" not in out
    assert "Ashgate" not in out
    assert "Kars F-type Prison" not in out
    assert "Northshire County Constabulary" not in out
    assert "Bridport Probation Service" not in out
    assert "HM Prison and Probation Service" in out
    assert "High Court" in out


def test_t3_multiword_military_and_police_ranks():
    text = (
        "The panel comprised Wing Commander Dunstable, Squadron Leader Fairweather,\n"
        "Flight Lieutenant Northcott, and Detective Inspector Hartnoll.\n"
    )
    out = _mask(text)
    for name in ("Dunstable", "Fairweather", "Northcott", "Hartnoll"):
        assert name not in out


def test_t3_chained_dotted_initials_with_parenthetical_relation():
    text = "Property belonging to the applicant, L. R., K. R. (their son) and K. K. was seized.\n"
    out = _mask(text)
    assert "L. R." not in out
    assert "K. R." not in out
    assert "K. K." not in out


def test_t3_plural_judges_panel_and_bracketed_maiden_name():
    text = (
        "Sitting: Briony Ashcombe, Ján Šikuta, judges, and Aldous Brackley, Section Registrar.\n"
        "Ms Laetitia Cardier (Nadia) Trelawney lodged the application.\n"
    )
    out = _mask(text)
    assert "Šikuta" not in out
    assert "Trelawney" not in out
    assert "Nadia" not in out


def test_t3_court_own_application_numbers_and_turkish_company():
    text = (
        "In the case of Ashcombe v. Ruritania (application no. 44123/98) the Court sat.\n"
        "The case originated in two applications against Ruritania (nos. 55101-55102/99) lodged with the Court "
        "on 4 April 2011 (no. 66201/11).\n"
        "The claimant worked for Anadolu Mermer A.Ş. until 2020.\n"
    )
    out = _mask(text)
    assert "44123/98" not in out
    assert "55101-55102/99" not in out
    assert "66201/11" not in out
    assert "Anadolu Mermer" not in out
