"""Invented-example unit tests for the 0.4.6 round 4 English legal text guard fixes."""
from __future__ import annotations

from ragbase_shield.engine import Masker, MemoryStore
from ragbase_shield.engine import en_model_legal as eml
from ragbase_shield.engine import locale as lc
from ragbase_shield.service import Service


def _mask(text: str, *, store: MemoryStore | None = None) -> str:
    st = store if store is not None else MemoryStore(locale="en")
    return Masker(st, locale="en", use_ner=False).mask(text).text


def test_a1_semicolon_chained_consolidated_appeal_protected():
    text = (
        "We act for Mr Aldous Ashcombe.\n"
        "In Bramwell v Bramwell; Northcott v Northcott [2006] UKHL 24 the House of Lords set the rule.\n"
    )
    out = _mask(text)
    assert "Bramwell v Bramwell; Northcott v Northcott [2006] UKHL 24" in out
    assert "Aldous Ashcombe" not in out


def test_c1_newspaper_law_report_citation_protected():
    text = (
        "Our client is Ms Briony Brackley.\n"
        "See Rowntree v Kilbride, The Times, 14 March 1998 for the limitation point.\n"
    )
    out = _mask(text)
    assert "Rowntree v Kilbride, The Times, 14 March 1998" in out
    assert "Briony Brackley" not in out


def test_f4_dotted_and_eu_corporate_forms_in_citations():
    text = (
        "Under Merriweather, B.V. v Thornbury, P.C., 412 F.3d 100 (2d Cir. 2005) the clause stands.\n"
        "Compare Stanegate, S.r.l. v Calloway, N.V. [2019] EWCA Civ 88.\n"
    )
    out = _mask(text)
    assert "Merriweather, B.V. v Thornbury, P.C., 412 F.3d 100 (2d Cir. 2005)" in out
    assert "Stanegate, S.r.l. v Calloway, N.V. [2019] EWCA Civ 88" in out


def test_e1_e5_welsh_and_irish_statutory_courts_protected():
    text = (
        "An appeal lies to Tribiwnlys Eiddo Preswyl Cymru and to the Ard-Chúirt.\n"
        "The High Court (An Ard-Chúirt) sits in Dublin.\n"
    )
    out = _mask(text)
    assert "Tribiwnlys Eiddo Preswyl Cymru" in out
    assert "Ard-Chúirt" in out
    assert eml.public_or_court_body("Tribiwnlys Eiddo Preswyl Cymru")
    assert eml.public_or_court_body("An Ard-Chúirt")


def test_e2_e3_e6_e7_all_caps_and_singular_holding_headings_stay_clear():
    text = (
        "1. AGRICULTURAL HOLDING\n"
        "The tenancy of an Agricultural Holding is governed by the Agricultural Holdings Act 1986.\n"
        "2. STATUTORY MANAGEMENT SERVICES\n"
        "Our client is Ashcombe Holdings Ltd and Mr Caspian Corrigan.\n"
    )
    out = _mask(text)
    assert "AGRICULTURAL HOLDING" in out
    assert "Agricultural Holding" in out
    assert "STATUTORY MANAGEMENT SERVICES" in out
    assert "Ashcombe" not in out
    assert "Caspian Corrigan" not in out


def test_e4_english_dictionary_words_not_fuzzy_masked():
    st = MemoryStore(locale="en")
    st.add("PERSON", "Aldous Probato", "aldous probato")
    text = "Probate applications require an oath. Mr Aldous Probato signed on 4 May 2026.\n"
    out = _mask(text, store=st)
    assert "Probate" in out
    assert "Probato" not in out


def test_e8_e9_cited_surname_stays_clear_when_one_word_surname_registered():
    st = MemoryStore(locale="en")
    st.add("PERSON", "Ashgate", "ashgate")
    text = "In Tremlow v Ashgate [1994] 2 WLR 77 the court held that Mr Ashgate was liable.\n"
    out = _mask(text, store=st)
    assert "Tremlow v Ashgate [1994] 2 WLR 77" in out
    assert "Mr Ashgate" not in out


def test_e15_official_court_buildings_protected():
    text = (
        "The hearing takes place at the Rolls Building and the Royal Courts of Justice.\n"
        "The criminal trial sits at the Old Bailey; Irish claims issue at Four Courts.\n"
    )
    out = _mask(text)
    assert "Rolls Building" in out
    assert "Royal Courts of Justice" in out
    assert "Old Bailey" in out
    assert "Four Courts" in out
    assert eml.drop_model_find("Rolls Building, 7 Rolls Buildings, Fetter Lane, London EC4A 1NL", 0, 61, "ADDRESS", [])


def test_f1_procedural_marriage_and_estate_citations_emit_surname():
    text = (
        "In re Marriage of Garrowby, 200 Cal. App. 4th 12 (2011) controls.\n"
        "See Estate of Pendleton, 412 F.3d 100 (9th Cir. 2005).\n"
    )
    surnames = lc.cited_surname_spans_en(text)
    words = {text[s:e] for s, e in surnames}
    assert "Garrowby" in words
    assert "Pendleton" in words


def test_f2_f3_erisa_and_probate_roles_and_heading_pairs_dropped_from_model():
    assert eml.contract_role_label("Alternate Payee")
    assert eml.contract_role_label("Plan Participant")
    assert eml.contract_role_label("Personal Representative")
    assert eml.drop_model_find("Alternate Payee", 0, 15, "PERSON", [])
    assert eml.drop_model_find("LEDGER - ARREARS", 0, 16, "PERSON", [])
    assert eml.drop_model_find("Residual Beneficiary", 0, 20, "PERSON", [])
    # Real people must never be dropped
    assert not eml.drop_model_find("Emmett Small", 0, 12, "PERSON", [])
    assert not eml.drop_model_find("Aldous Ashcombe", 0, 15, "PERSON", [])


def test_f5_and_e10_canary_keeps_common_word_and_law_acronyms_clear(tmp_path, monkeypatch):
    monkeypatch.setenv("RAGBASE_SHIELD_LOCALE", "en")
    folder = tmp_path / "m1"
    folder.mkdir()
    (folder / "note.txt").write_text("File note.\n", encoding="utf-8")
    svc = Service(tmp_path / "vault")
    code = svc.add_dossier(folder)["code"]
    svc.register(code, "PERSON", "Emmett Small")
    svc.register(code, "PERSON", "CPR")
    d = svc._dossier(code)
    out = svc._guard(
        "SMALL ESTATE AFFIDAVIT\n"
        "Small estate administration applies under CPR Part 72 and CPR 7.4.\n"
        "This is a small estate. Small stated that Emmett Small signed it.\n",
        d,
    )
    assert "SMALL ESTATE AFFIDAVIT" in out
    assert "Small estate administration" in out
    assert "a small estate" in out
    assert "CPR Part 72" in out
    assert "CPR 7.4" in out
    assert "Emmett Small" not in out
    assert "Small stated" not in out


def test_f6_determiner_before_common_first_name_stays_clear():
    st = MemoryStore(locale="en")
    st.add("PERSON", "Will Harrison", "will harrison")
    text = (
        "We act for Will Harrison regarding the Will and his Will dated 4 May 2026.\n"
        "Please ask Will to sign the original Will.\n"
    )
    out = _mask(text, store=st)
    assert "the Will" in out
    assert "his Will" in out
    assert "original Will" in out
    assert "Will Harrison" not in out
    assert "ask Will" not in out
