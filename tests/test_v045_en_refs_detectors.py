"""0.4.5, group refs: English matter references and court case numbers (engine/detectors_refs_en.py).

All values are invented. Rules: English reference lines of letters ("Our ref", "Your ref", "please quote"), US
court captions ("Case No.", "Index No.", "Docket No.", "Cause No."), CM/ECF docket numbers, HMCTS CE-File claim
numbers and FamilyMan case numbers. Published citations, statute sections, rules and forms stay readable. French
texts never run these detectors.
"""
import pytest

from ragbase_shield.engine import Masker, MemoryStore
from ragbase_shield.engine import detectors as det


def _refs_module():
    """Imported inside the tests, so that on 0.4.4 each test fails on its own behaviour."""
    from ragbase_shield.engine import detectors_refs_en as refs
    return refs


def en_refs(text):
    """The values that the new English detectors find in ``text``."""
    return sorted({text[c.start:c.end] for c in det.detect_candidates(text, lang="en") if c.detector.startswith("en_")})


# ---------------------------------------------------------------------------
# a. Matter and client references after an English label
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("text, value", [
    ("Our ref: QX/LIT/JKB/7731\n\nWithout prejudice", "QX/LIT/JKB/7731"),
    ("Your ref BW/CON/4471\nDate: 3 May 2027", "BW/CON/4471"),
    ("Please reply quoting QX/LIT/JKB/7731 in all letters.", "QX/LIT/JKB/7731"),
    ("instructed by Lark Fenwick LLP (ref. ZK/WRB/5512).", "ZK/WRB/5512"),
    ("Ref. 4471/MW/CONV. We act for the lessee.", "4471/MW/CONV"),
    ("the motor insurer wrote (insurer ref. LKA/MV/27/66190) to us", "LKA/MV/27/66190"),
    ("Please bill to our client-matter no. 30417-0002 this month", "30417-0002"),
    ("Client-matter: 30418-0005 (warehouse lease)", "30418-0005"),
    ("Opened as client-matter no.: 30519-0001 on Monday", "30519-0001"),
    ("time recorded in matter 30418-0005 last week", "30418-0005"),
    ("Matter: QX/EMP/RTL/0907 (unfair dismissal)", "QX/EMP/RTL/0907"),
    ("Matter no. 77310.0042 opened today", "77310.0042"),
    ("The lender filed a financing statement, UCC filing no. 2027-004-88112, in May.", "2027-004-88112"),
    ("File no. LN/27/004417", "LN/27/004417"),
    ("Client no. 40311 has a credit balance", "40311"),
])
def test_matter_references_are_one_span(text, value):
    assert en_refs(text) == [value]


# ---------------------------------------------------------------------------
# b. Court case numbers
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("text, value", [
    ("Case No. 3:27-cv-04411-JKL\nCOMPLAINT FOR DAMAGES", "3:27-cv-04411-JKL"),
    ("In re a debtor in possession, Case No. 2:27-bk-10234 (jointly administered)", "2:27-bk-10234"),
    ("filed in 5:27-cr-00871 last week", "5:27-cr-00871"),
    ("Adv. Proc. No. 2:27-ap-00119", "2:27-ap-00119"),
    ("The docket 1:27CV00418 shows", "1:27CV00418"),
    ("The agency closed Charge No. 431-2027-00417 in June.", "431-2027-00417"),
    ("Index No. 994271/2027 (Sup. Ct.)", "994271/2027"),
    ("Docket No. CV-27-0041177", "CV-27-0041177"),
    ("Cause No. DC-27-04417 in the district court", "DC-27-04417"),
    ("Chapter 11 Case No. 27-10419", "27-10419"),
    ("Claim No. 7QZ40193 was issued on 2 May.", "7QZ40193"),
    ("enforce the judgment under claim number 7QZ40193 in the County Court", "7QZ40193"),
    ("Employment Tribunal case number 6099417/2027", "6099417/2027"),
    ("Case: HV-0417-27 listed for a first appointment", "HV-0417-27"),
    ("judgment debt under KB-2027-000417 remains unpaid", "KB-2027-000417"),
    ("the claim (claim no. KB-2027-000417) was stayed", "KB-2027-000417"),
    ("Court ref: HT-2027-000215", "HT-2027-000215"),
    ("the Administrative Court (AC-2027-LON-000123)", "AC-2027-LON-000123"),
    ("Record No. 2027/4417P in the High Court", "2027/4417P"),
    ("see the court file DF27-00417 for the decree", "DF27-00417"),
])
def test_case_numbers_are_found(text, value):
    assert en_refs(text) == [value]


# ---------------------------------------------------------------------------
# c. What stays readable
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("text", [
    "As held in Robinson v Chief Constable of West Yorkshire Police [2018] UKSC 4, a duty arose.",
    "Brown v. Board of Education, 347 U.S. 483 (1954); Caparo Industries plc v Dickman [1990] 2 AC 605.",
    "Palsgraf v. Long Island R.R. Co., 248 N.Y. 339 (1928); Matter of Aho, 39 N.Y.2d 241 (1976).",
    "See Carlill v Carbolic Smoke Ball Co [1893] 1 QB 256 and [2027] EWHC 4417 (KB).",
    "under 29 U.S.C. § 216(b) and Rule 56(a), with Form N1 and CPR Part 7.",
    "Regulation (EU) 2016/679, Directive 95/46/EC and S.I. 2013/1237 apply.",
    "In Case C-311/18 the Court of Justice ruled; see also Case T-604/18.",
    "See Smith v. Jones, No. 1:19-cv-01234, 2020 WL 123456 (S.D.N.Y. Jan. 2, 2020).",
    "Reference: Article 8 ECHR. Ref: CPR 31.16. Ref. 12.3.4 of the lease.",
    "The case no longer turns on the facts. The claim 2027-28 is seasonal.",
    "We will file 2027 returns. This matter 1234 times. Matter: 2027 annual review.",
    "Ref 2,500.00 USD was paid; quoting 4500 as the price; at 10:30 the case resumed.",
    "Call 020 7946 0991 on 3 May 2027 about the lease of 12 March 2026.",
    "The meeting is at 1:30 on 12/05/2027; see clause 4.2.1 and Schedule 3.",
    "Your ref: -\nOur ref: (none yet)",
])
def test_legal_and_ordinary_text_stays_readable(text):
    assert en_refs(text) == []


# ---------------------------------------------------------------------------
# French texts never run the new detectors
# ---------------------------------------------------------------------------

def test_detectors_are_english_only():
    refs = _refs_module()
    for f in refs.DETECTORS_REFS_EN:
        assert getattr(f, "langs", None) == ("en",)
        assert f in det.DETECTORS_EN


@pytest.mark.parametrize("text", [
    "Notre réf. : QX/LIT/JKB/7731. Votre réf. BW/CON/4471. Dossier n° 2027-004-88112.",
    "Affaire n° RG 27/04417, KB-2027-000417, 3:27-cv-04411 : le tribunal a statué.",
])
def test_french_detection_has_no_english_reference(text):
    assert not [c for c in det.detect_candidates(text, lang="fr") if c.detector.startswith("en_")]


def test_french_masked_output_is_unchanged(monkeypatch):
    text = ("Maître Ondine Valcourt, Notre réf. : QX/LIT/JKB/7731. Le tribunal judiciaire a fixé l'affaire "
            "RG n° 27/04417 à l'audience du 3 mai 2027. Matter : KB-2027-000417, client n° 30417-0002.")
    refs = _refs_module()
    with_refs = Masker(MemoryStore(locale="fr"), locale="fr", use_ner=False).mask(text).text
    without = tuple(d for d in det._en_detectors() if d not in refs.DETECTORS_REFS_EN)
    monkeypatch.setattr(det, "_en_detectors", lambda: without)
    assert Masker(MemoryStore(locale="fr"), locale="fr", use_ner=False).mask(text).text == with_refs


# ---------------------------------------------------------------------------
# Through the masker (English)
# ---------------------------------------------------------------------------

def test_masker_masks_the_whole_reference_and_its_repeats():
    text = ("Dear Sir,\nOur ref: QX/LIT/JKB/7731\nWe write about the claim against your client. Please reply "
            "quoting QX/LIT/JKB/7731. The court file is Case No. 3:27-cv-04411-JKL and the earlier ruling in "
            "Donoghue v Stevenson [1932] AC 562 applies under Rule 12(b)(6).")
    out = Masker(MemoryStore(locale="en"), locale="en", language="en", use_ner=False).mask(text).text
    for gone in ("QX", "LIT", "JKB", "7731", "04411"):
        assert gone not in out
    for kept in ("[1932] AC 562", "Rule 12(b)(6)", "Our ref:", "Case No."):
        assert kept in out
