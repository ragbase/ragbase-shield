"""v0.4.5 round 2 (orgs group): the legal form or head word of an organisation is part of the masked name.

Rules and sources (no value of any test set; every company and person below is invented):
- ISO 20275 Entity Legal Forms code list (GLEIF) for Ireland, the United Kingdom and the US states; Companies Act
  2014 (Ireland: DAC, CLG, UC, ULC, PUC, PULC, Teoranta), ICAV Act 2015, Companies Act 2006 s.58-59 and the CIC
  Regulations 2005 (UK: CIC, Cyf), Charities Act 2011 (CIO); US state statutes (P.C., P.A., Chtd., PBC, LLLP, L3C,
  RLLP), OCC and OTS bank names (N.A., F.S.B.). A form of one jurisdiction or one profession narrows the company
  down, so it is masked with the name. The forms every register uses (Ltd, Limited, plc, LLC, LLP, LP, Inc, Corp,
  Corporation, Co, PLLC) stay readable as before.
- "Company" written out as the last word of a name, and the spelled-out forms of the registers (Building Society,
  Credit Union, Friendly Society, Professional Corporation ...).
- The Scottish firm suffix "WS" (Writers to the Signet).
- Sector head nouns (NAICS 2022, UK SIC 2007, the regulators' names of regulated bodies): "... Surveyors",
  "... Tree Care", "... Physical Therapy & Rehab", "... Funeral Directors", "... Thrift & Loan".
"""
from __future__ import annotations

import pytest

from ragbase_shield.engine import Masker, MemoryStore


def mask(text: str, lang: str = "en") -> str:
    return Masker(MemoryStore(locale=lang), locale=lang, use_ner=False, language=lang).mask(text).text


@pytest.mark.parametrize("text, gone", [
    ("The employer is Kilbarron Data Systems DAC, a company registered in Ireland.", ["Kilbarron", "DAC"]),
    ("Please serve the notice on Brennock Harbour Fisheries CLG before Friday.", ["Brennock", "CLG"]),
    ("The fund is Ardmeen Capital Growth ICAV and it is managed in Dublin.", ["Ardmeen", "ICAV"]),
    ("The landlord, Corrandulla Lettings Teoranta, refused the repair.", ["Corrandulla", "Teoranta"]),
    ("The grant went to Pennant Valley Arts CIC for the summer project.", ["Pennant", "CIC"]),
    ("A cheque from Bryngwyn Slate Cyf was returned unpaid.", ["Bryngwyn", "Cyf"]),
    ("Please write to Hartwell Ossory, P.C. about the deposition.", ["Hartwell", "P.C."]),
    ("Copy to Lindqvist Marrow, P.A., attn. the litigation team.", ["Lindqvist", "P.A."]),
    ("The trustee is Wexcombe Fiduciary Bank, N.A. under the indenture.", ["Wexcombe", "N.A."]),
    ("Our client's policy was issued by Redwater Prairie Title Insurance Company in 2019.", ["Redwater", "Company"]),
    ("Their mortgage is with Brackenfold Building Society and the arrears are small.", ["Brackenfold", "Society"]),
    ("Send the balance to Quillmoor Federal Credit Union by wire.", ["Quillmoor", "Credit Union"]),
    ("Fraser Lindsay\nPartner\nAbercairn Lindsay WS\n12 Queen Street, Edinburgh EH2 1JE", ["Abercairn", "WS"]),
    ("The carrier is Pecos Vale County Mutual Insurance Company. Later Pecos Vale paid the claim.",
     ["Pecos", "Mutual"]),
])
def test_covered_form_is_masked_with_the_name(text, gone):
    out = mask(text)
    for word in gone:
        assert word not in out, out
    assert "COMPANY_A" in out


@pytest.mark.parametrize("text, kept", [
    ("The supplier, Hollins Varrow Glassworks Ltd, delivered the goods late.", "Ltd"),
    ("The buyer, Tamsin Brooke Inc., paid the deposit.", "Inc."),
    ("The note is payable to Corvane Lending LLC on demand.", "LLC"),
    ("Counsel instructed by Whitlock Amberley LLP filed the defence.", "LLP"),
    ("The lessor is Grantholm Estates plc, a public company.", "plc"),
])
def test_common_forms_stay_readable(text, kept):
    out = mask(text)
    assert kept in out, out
    assert "COMPANY_A" in out


@pytest.mark.parametrize("text, gone", [
    ("Mr Tom Penhallow of Penhallow Tree Care inspected the roots.", ["Tree Care"]),
    ("Ms Orla Brandt of Calderwyn Hythe Surveyors inspected the roof in March.", ["Calderwyn", "Surveyors"]),
    ("A loan from Westbury Thrift & Loan was secured on the house.", ["Westbury", "Thrift"]),
    ("PT: Ardlow Physical Therapy & Rehab, twice a week since October.", ["Ardlow", "Therapy", "Rehab"]),
    ("The funeral account of Garvagh & Mullan Funeral Directors was paid from the estate.", ["Garvagh", "Funeral"]),
    ("A legacy of 5,000 pounds goes to the Lissadell Puffin Sanctuary for its work.", ["Lissadell", "Sanctuary"]),
    ("Dr Asha Venn of Glenmore Medical Practice signed the report.", ["Glenmore", "Practice"]),
    ("Counsel: Jane Ellery, Marrowgate Chambers", ["Jane", "Ellery"]),
])
def test_sector_head_ends_the_name(text, gone):
    out = mask(text)
    for word in gone:
        assert word not in out, out


@pytest.mark.parametrize("text", [
    "The mortgagee is the Cheviot & Tweed Building Society of Berwick.",
    "The lender is Marrowby & Kell Building Society of Hexham, a mutual.",
])
def test_two_readings_of_one_name_are_joined(text):
    out = mask(text)
    assert "&" not in out and "Society" not in out and out.count("COMPANY_") == 1, out


def test_short_form_of_a_masked_org_is_the_same_org():
    out = mask("The survey was done by Calderwyn Hythe Surveyors in May. Later Calderwyn Hythe sent its invoice.")
    assert "Calderwyn" not in out and out.count("COMPANY_A") == 2, out


@pytest.mark.parametrize("text", [
    "The Federal Credit Union Act sets the rules for credit unions in the United States.",
    "The court applied the Practice Direction on witness statements.",
    "Physical therapy twice a week was prescribed by the doctor.",
    "The Building Societies Act 1986 governs every building society in the United Kingdom.",
    "The Law Society and the Bar Council issued joint guidance.",
    "The King's Bench Chambers list starts at ten, before the Judge in Chambers.",
    "John Chambers and Sarah Chambers are the joint tenants.",
    "The company was formed as a limited company and later became a plc.",
    "The Company shall pay the Purchase Price at Closing.",
    "Their surgery hours are posted on the door of the practice.",
    "The Senate Chambers were closed for repairs.",
    "A professional corporation may practise law in the state.",
])
def test_ordinary_legal_text_stays(text):
    out = mask(text)
    assert "COMPANY_" not in out, out


@pytest.mark.parametrize("text", [
    "La société Kilbarron Data Systems DAC a été mise en demeure le 3 mars.",
    "Le cabinet Hartwell Ossory, P.C. représente la partie adverse.",
    "Maître Durand, avocat au barreau de Lyon, Chambers & Associés.",
    "La Caisse Westbury Thrift & Loan a consenti un prêt.",
    "Le Practice Direction anglais ne s'applique pas en France.",
])
def test_french_text_never_reaches_the_english_rules(text, monkeypatch):
    from ragbase_shield.engine import en_orgs

    def boom(*a, **k):
        raise AssertionError("an English org rule ran on French text")

    for name in ("cover_form_end", "extension_head", "rule_sector_heads", "drop_contract_terms", "county_led",
                 "state_not_person", "DefinedTerms"):
        monkeypatch.setattr(en_orgs, name, boom)
    fr = Masker(MemoryStore(locale="fr"), locale="fr", use_ner=False, language="fr").mask(text).text
    assert "COMPANY_" not in fr
