"""0.4.5, group refs, after the review: the French canary path, citations of unreported decisions, common nouns
with a colon, more caption and billing labels, a value on the next line, lists after one label, product codes.

All names and values are invented. Tests go through the masker or the service, not only the detector.
"""
from pathlib import Path

import pytest

from ragbase_shield import service
from ragbase_shield.engine import Masker, MemoryStore
from ragbase_shield.engine import detectors as det


def mask_en(text: str) -> str:
    return Masker(MemoryStore(locale="en"), locale="en", language="en", use_ner=False).mask(text).text


def found_en(text: str) -> list[str]:
    """The CASE_REF values that the English pass finds in ``text``."""
    return sorted({text[c.start:c.end] for c in det.detect_candidates(text, lang="en")
                   if c.kind == "CASE_REF" and c.detector.startswith("en_")})


# ---------------------------------------------------------------------------
# B1. The canary (lang=None) of guard_output on a French dossier is the same as 0.4.4
# ---------------------------------------------------------------------------

@pytest.fixture
def _fresh_service(monkeypatch):
    monkeypatch.delenv("RAGBASE_SHIELD_MULTI_DOSSIER", raising=False)
    monkeypatch.delenv("RAGBASE_SHIELD_DOSSIER", raising=False)
    service.reset()
    yield
    service.reset()


def test_french_dossier_guard_output_still_hides_a_registered_number(tmp_path: Path, _fresh_service):
    folder = tmp_path / "cabinet" / "Dossier fictif"
    folder.mkdir(parents=True)
    (folder / "courrier.txt").write_text(
        "Courrier fictif. Numéro de police : PLC-2026-118842, assureur Mutuelle Orvande.\n"
        "La société Brenquille conteste la décision du 4 juin 2026.\n", encoding="utf-8")
    code = service.add_dossier(folder)["code"]
    service.scan_dossier(code)
    out = service.default().guard_output("Projet. Numéro de police : PLC-2026-118842, à rappeler.", code)
    assert "PLC-2026-118842" not in out


def test_the_canary_does_not_run_the_english_reference_detectors():
    text = "Numéro de sinistre : SIN-2026-118842. Notre réf. : WV/CTX/8812. Case No. 3:26-cv-07712."
    assert not [c for c in det.detect_candidates(text) if c.detector.startswith("en_")]


# ---------------------------------------------------------------------------
# B2. Docket numbers in citations of unreported or pending decisions stay readable (The Bluebook 10.8.1)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("text, docket", [
    ("See Harlow v. Benning, No. 2:21-cv-03390 (D.N.J. Mar. 4, 2022).", "2:21-cv-03390"),
    ("Pyle v. Ostrander, Case No. 4:19-cv-00871, ECF No. 62 (N.D. Tex. 2020).", "4:19-cv-00871"),
    ("Pyle v. Ostrander, No. 4:19-cv-00871, 2020 LEXIS 77120 (N.D. Tex. 2020).", "4:19-cv-00871"),
    ("United States v. Kessel, No. 3:17-cr-00219 (W.D. Wash. filed Jan. 9, 2017).", "3:17-cr-00219"),
    ("In re Fallowmere Holdings, No. 1:20-bk-11402 (Bankr. D. Del. 2021).", "1:20-bk-11402"),
])
def test_citation_docket_stays_readable(text, docket):
    assert docket in mask_en(text)


def test_caption_docket_is_still_masked():
    out = mask_en("Harlow v. Benning\nCase No. 2:26-cv-05518-PQR\nCOMPLAINT FOR DAMAGES")
    assert "05518" not in out
    assert "Case No." in out and "COMPLAINT FOR DAMAGES" in out


# ---------------------------------------------------------------------------
# S1. A common noun with only a colon does not mask a plain number
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("text, kept", [
    ("In that case: 3200 units were returned.", "3200"),
    ("In any case: 1800 employees were consulted.", "1800"),
    ("The index: 6400 points at the close.", "6400"),
    ("Charge: 2750 per day for the expert.", "2750"),
    ("In this matter: 5300 pages were disclosed.", "5300"),
    ("Record: 1416 sales in the quarter.", "1416"),
    ("Client: 3900 hours were billed.", "3900"),
])
def test_common_noun_and_colon_keeps_a_plain_number(text, kept):
    assert kept in mask_en(text)


@pytest.mark.parametrize("text, value", [
    ("Case: 2:26-mc-00418", "2:26-mc-00418"),
    ("Claim: 9TR40517", "9TR40517"),
])
def test_common_noun_and_colon_with_a_reference_shape_is_found(text, value):
    assert found_en(text) == [value]


# ---------------------------------------------------------------------------
# S2 to S5. More labels, and a value on the next line
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("text, value", [
    ("Civil Action No. 26-3381 (ABJ)", "26-3381"),
    ("Adversary Proceeding No. 26-50731", "26-50731"),
    ("Client/Matter: 61845-0012", "61845-0012"),
    ("Client/Matter No. 61845.0012", "61845.0012"),
    ("Matter ID: 61845-0012", "61845-0012"),
    ("Our ref:\nWV/CTX/8812\nDear Sirs", "WV/CTX/8812"),
])
def test_more_labels_are_found(text, value):
    assert found_en(text) == [value]
    assert value not in mask_en(text)


def test_value_on_the_next_line_takes_one_line_only():
    assert found_en("Our ref: WV/CTX/8812\n\nDear Sirs") == ["WV/CTX/8812"]


# ---------------------------------------------------------------------------
# S6. A list of values after one label
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("text, values", [
    ("Case Nos. 26-10557 and 26-10558 (jointly administered)", ["26-10557", "26-10558"]),
    ("Matter No. 61845-0012 / 61846-0003", ["61845-0012", "61846-0003"]),
    ("Docket Nos. 26-4410, 26-4411 & 26-4412", ["26-4410", "26-4411", "26-4412"]),
])
def test_list_after_one_label(text, values):
    assert found_en(text) == values
    out = mask_en(text)
    for v in values:
        assert v not in out


def test_list_stops_at_another_layout():
    assert found_en("Case No. 26-10557 and 2026 was a hard year.") == ["26-10557"]


# ---------------------------------------------------------------------------
# S7. A product code with the family court shape and no label stays readable
# ---------------------------------------------------------------------------

def test_product_codes_stay_readable():
    text = "Part number QR41C55102 and TB09D77810 were shipped to the warehouse."
    assert found_en(text) == []
    out = mask_en(text)
    assert "QR41C55102" in out and "TB09D77810" in out


def test_family_court_number_after_a_label_is_found():
    assert found_en("Case No: HB26C00731 listed for a hearing") == ["HB26C00731"]
