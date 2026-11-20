"""v0.4.5 (robust group): English company name edges.

Rules and sources (no value of any test set):
- UK legal forms (Companies House, Companies Act 2006 s.58-59, CIC Regulations 2005; Charity Commission CIO;
  Welsh "Cyf"; EU Regulation 2157/2001 art. 11 "SE"). "plc" is also written in lower case (s.58 "p.l.c.").
- Irish forms (Companies Registration Office, Companies Act 2014): DAC, CLG, UC, ULC, Teoranta.
- US forms (state business entity statutes; OCC national banks): L.L.C., P.A., N.A., PBC, Chtd. ("L.C." is not
  listed: after a judge's name it is the Lord Chancellor.)
  Letters with dots ("L.L.C.") are one initials token: a form only when no capitalised word follows it.
- Weak forms (CIO, SE, UC, PBC) need two name words before them: they are also ordinary capital words.
- "Building Society" (Building Societies Act 1986) is a spelled-out form. "Chambers" is NOT a company suffix (it
  is a common surname and the name of rooms of a court or a house).
- The legal form itself stays readable (product policy since v0.3) for the common forms (Ltd, plc, LLC, Inc...).
  v0.4.5 round 2 (orgs): a form of one jurisdiction or profession (DAC, UC, CLG, ULC, CIO, SE, N.A., Teoranta,
  Building Society) is masked with the name; tests/test_v045_en_r2_orgs_forms.py checks that.

Every company and person below is invented.
"""
from __future__ import annotations

import pytest

from ragbase_shield.engine import Masker, MemoryStore
from ragbase_shield.engine import locale as lc


def mask(text: str, lang: str = "en") -> str:
    return Masker(MemoryStore(locale=lang), locale=lang, use_ner=False, language=lang).mask(text).text


@pytest.mark.parametrize("text, hidden, kept", [
    ("The supplier, Hollins & Varrow Glassworks plc, delivered the goods late.", ["Glassworks", "Varrow"], "plc"),
    ("The buyer was Tullamore Hillside Seed DAC, an Irish company, which paid in full.", ["Hillside", "Seed"], ""),
    ("The claim against Rathmore Kestrel UC was settled out of court.", ["Rathmore", "Kestrel"], ""),
    ("The members of Glenvane Sports CLG met in the spring to approve the accounts.", ["Glenvane"], ""),
    ("A notice was sent to Quarrington Estates ULC about the arrears of rent.", ["Quarrington"], ""),
    ("The charity Selbourne Housing CIO filed its accounts late this year.", ["Selbourne", "Housing"], ""),
    ("Marlow Aeronautics SE and the claimant signed the settlement agreement.", ["Marlow", "Aeronautics"], ""),
    ("The lease was signed with Ortell Haulage L.L.C. last week by both parties.", ["Ortell", "Haulage"], "L.L.C."),
    ("The escrow is held by Pellgrave Fenmoor, N.A. for the buyer and seller.", ["Pellgrave", "Fenmoor"], ""),
    ("The creditor list names Corrib Lane Kilnworks Teoranta as the main supplier.", ["Corrib", "Kilnworks"],
     ""),
    ("The mortgage lender, Kelderby Building Society, wrote to the borrower.", ["Kelderby"], ""),
])
def test_company_name_edges(text, hidden, kept):
    out = mask(text)
    for word in hidden:
        assert word not in out, out
    assert "COMPANY_A" in out
    if kept:
        assert kept in out


@pytest.mark.parametrize("text", [
    "The application was heard in Chambers before the district judge on the first open date.",
    "The CIO of the company approved the new data policy before the audit.",
    "She later worked in the SE region of the country for ten years.",
    "A plc is a public company whose shares may be offered to the public.",
    "Payment terms: N/A. Delivery terms: N/A. The buyer pays on receipt of the goods.",
    "The Building Society Ombudsman scheme was replaced by the Financial Ombudsman Service.",
    "The King's Bench Chambers list starts at ten, before the Judge in Chambers.",
    "The application in Chambers was adjourned, and the Chancery Chambers list was full.",
    "The defendant owed the claimant a duty of care under the general law of negligence.",
    "The Law Society publishes guidance on client care letters for solicitors.",
])
def test_ordinary_english_text_stays(text):
    assert mask(text) == text


def test_initials_with_dots_stay_a_person():
    out = mask("The report was written by Delphine P.A. Venn and sent to the court last week.")
    assert "COMPANY" not in out and "Venn" not in out


def test_lower_case_form_is_english_only():
    assert lc.legal_form("plc", lc.bundle("en")) == "strong"
    assert lc.legal_form("plc", lc.bundle("fr")) is None


@pytest.mark.parametrize("text", [
    "Il se trouve que la société a payé la facture en retard, selon le gérant.",
    "Le dossier a été plaidé en chambre du conseil devant la juridiction compétente.",
    "La SE et la SAS sont des formes de société prévues par le code de commerce.",
])
def test_french_text_unchanged(text):
    assert mask(text, "fr") == text
