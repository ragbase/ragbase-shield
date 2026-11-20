"""v0.4.5 round 2 (orgs group): the legal form or head word of an organisation is part of the masked name.

Rules and sources (every company and person below is invented):
- ISO 20275 Entity Legal Forms code list v1.6 (GLEIF, 2026-02-19), rows for Ireland, the United Kingdom and the
  US states. A form that only one jurisdiction or one profession uses narrows the company down, so it is masked
  with the name: Ireland DAC, CLG, UC, ULC, PUC, PULC, ICAV, Teoranta/Teo. and the Irish-language cga, ctr, cpt;
  UK CIC, CIO, Cyf, BenCom, PFLP, UKEIG; US P.C., P.A., PSC, PLLP, SSB, Chtd./Chartered, PBC, LLLP, L3C, RLLP,
  N.A., F.S.B. State statutes add APC and APLC (Cal. Corp. Code s.13409, La. R.S. 12:1090), S.C. (Wis. Stat.
  s.180.1903), P.S. (RCW 18.100.120); the Scottish CIO is a SCIO (Charities and Trustee Investment (Scotland) Act
  2005). The forms every register uses (Ltd, Limited, plc, LLC, LLP, LP, Inc, Corp, Corporation, Co, PLLC) stay
  readable as before.
- The spelled-out forms of the registers (Building Society, Credit Union, Community Benefit Society, Co-operative
  Society, National Association, A Professional Corporation), with or without a comma where the statute writes one.
- Sector head nouns (NAICS 2022 and UK SIC 2007 titles): "... Valuers", "... Plumbing and Heating".
"""
from __future__ import annotations

import pytest

from ragbase_shield.engine import Masker, MemoryStore


def mask(text: str, lang: str = "en") -> str:
    return Masker(MemoryStore(locale=lang), locale=lang, use_ner=False, language=lang).mask(text).text


@pytest.mark.parametrize("text, gone", [
    ("The employer is Quenby Data Systems DAC, a company registered in Ireland.", ["Quenby", "DAC"]),
    ("Please serve the notice on Tullagreen Marine Survey CLG before Friday.", ["Tullagreen", "CLG"]),
    ("The fund is Durnamoy Capital Growth ICAV and it is managed in Cork.", ["Durnamoy", "ICAV"]),
    ("The employer is Cappoquinn Teicneolaíocht CGA, Galway.", ["Cappoquinn", "CGA"]),
    ("The grant went to Isselby Arts Collective CIC for the summer project.", ["Isselby", "CIC"]),
    ("A cheque from Glasnevan Slate Cyf was returned unpaid.", ["Glasnevan", "Cyf"]),
    ("Please write to Vardock Pellmore, P.C. about the deposition.", ["Vardock", "P.C."]),
    ("Counsel: Ostravel Rennard, APC, Fresno.", ["Ostravel", "APC"]),
    ("The firm Hollenby Quarrel, PSC filed the answer in Lexington.", ["Hollenby", "PSC"]),
    ("Kintravel Brook, S.C. represents the plaintiff in Madison.", ["Kintravel", "S.C."]),
    ("Penrowan Ridge Dental, P.S. provided the records.", ["Penrowan", "P.S."]),
    ("The charity Lunefield Bothy Trust SCIO owns the hut.", ["Lunefield", "SCIO"]),
    ("Ostrevell Vell PLLP is the auditor.", ["Ostrevell", "PLLP"]),
    ("Grant paid to Brackwater Bikes CBC in Neath.", ["Brackwater", "CBC"]),
    ("The trustee is Trevassa Fiduciary Bank, N.A. under the indenture.", ["Trevassa", "N.A."]),
    ("The account is held at Quenby Harbor Bank, National Association in Toledo.",
     ["Quenby", "National Association"]),
    ("The lender is Isselby Valley Savings Bank, SSB.", ["Isselby", "SSB"]),
    ("Their mortgage is with Durnamoy Building Society and the arrears are small.", ["Durnamoy", "Society"]),
    ("The shop is run by Penrowan Community Benefit Society.", ["Penrowan", "Benefit"]),
    ("Membership of Kintravel Valley Co-operative Society ended in May.", ["Kintravel", "Co-operative"]),
    ("Our client\nGlasnevan Rennard WS\nby email only", ["Glasnevan", "WS"]),
])
def test_covered_form_is_masked_with_the_name(text, gone):
    out = mask(text)
    for word in gone:
        assert word not in out, out
    assert "COMPANY_A" in out, out


@pytest.mark.parametrize("text, kept", [
    ("The supplier, Lunefield Varrow Glassworks Ltd, delivered the goods late.", "Ltd"),
    ("The note is payable to Brackwater Lending LLC on demand.", "LLC"),
    ("Counsel instructed by Trevassa Amberley LLP filed the defence.", "LLP"),
])
def test_common_forms_stay_readable(text, kept):
    out = mask(text)
    assert kept in out and "COMPANY_A" in out, out


def test_partnership_with_a_comma_form():
    """Review S2: "Name & Name, P.A." is the most common US firm form; the form goes with the name."""
    for text in ("Defendant Ostrevell & Vell, P.A. moved to dismiss.",
                 "The respondent, Ostrevell & Vell, P.A., moved for costs."):
        out = mask(text)
        assert "Ostrevell" not in out and "P.A." not in out and "COMPANY_A" in out, out


@pytest.mark.parametrize("text, gone", [
    ("Durnamoy Plumbing and Heating fitted the boiler.", ["Durnamoy", "Heating"]),
    ("Polwhele Roofing & Guttering came twice in May.", ["Polwhele", "Guttering"]),
    ("Records were requested from Cappoquinn Dental Surgery last week.", ["Cappoquinn", "Surgery"]),
])
def test_sector_head_ends_the_name(text, gone):
    out = mask(text)
    for word in gone:
        assert word not in out, out


@pytest.mark.parametrize("text", [
    "The office is in Columbia, SC 29201 near the courthouse.",
    "P.S. Please call me before Friday.",
    "The Plumbing and Heating Code applies to the works.",
    "The Federal Credit Union Act sets the rules for credit unions.",
    "A Registered Society must file annual returns with the FCA.",
    "The Co-operative Society movement began in Rochdale.",
])
def test_ordinary_text_stays(text):
    out = mask(text)
    assert "COMPANY_" not in out, out


@pytest.mark.parametrize("text", [
    "La société Quenby Data Systems DAC a été mise en demeure le 3 mars.",
    "Le cabinet Ostravel Rennard, APC représente la partie adverse.",
    "La mutuelle Penrowan Community Benefit Society a accordé le prêt.",
    "L'entreprise Durnamoy Plumbing and Heating a posé la chaudière.",
])
def test_french_text_never_reaches_the_english_rules(text, monkeypatch):
    from ragbase_shield.engine import en_orgs

    def boom(*a, **k):
        raise AssertionError("an English org rule ran on French text")

    for name in ("cover_form_end", "extension_head", "rule_sector_heads", "drop_contract_terms", "county_led",
                 "state_not_person", "DefinedTerms", "role_follows"):
        monkeypatch.setattr(en_orgs, name, boom)
    Masker(MemoryStore(locale="fr"), locale="fr", use_ner=False, language="fr").mask(text)
