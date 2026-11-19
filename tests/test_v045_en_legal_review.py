"""v0.4.5 (legal): fixes after the hostile review (D1 to D14). Invented data only: no name, value or sentence of
the development set.

Each test shows one defect of the first version of the legal rules: a person or a company that 0.4.4 masked
and that the new rules left readable, or a legal form that stayed broken. French texts keep their output.
"""
from __future__ import annotations

import pytest

from ragbase_shield.engine import Masker, MemoryStore
from ragbase_shield.engine import locale as lc
from ragbase_shield.engine.normalize import fold, tokens


def masked(text: str) -> str:
    return Masker(MemoryStore(locale="en"), locale="en", language="en", use_ner=False).mask(text).text


def protected(text: str) -> list[str]:
    f = fold(text)
    iv = lc.protected_intervals_en(text, f, tokens(f.text))
    return [text[s:e] for s, e in zip(iv._starts, iv._ends)]


# D1: an NHS body must not take a person joined by "and" into its protected name.
@pytest.mark.parametrize("text, person, body", [
    ("Between Margery Toller and Dunsford Community NHS Trust, the claim was settled.", "Toller",
     "Dunsford Community NHS Trust"),
    ("Claimant Oliver Penhallow and Ravensby General NHS Trust attended.", "Penhallow", None),
    ("Respondent Dr Esther Quayle and Tamsworth Hospitals NHS Foundation Trust agreed.", "Quayle",
     "Tamsworth Hospitals NHS Foundation Trust"),
])
def test_person_before_and_is_not_part_of_an_nhs_body(text, person, body):
    out = masked(text)
    assert person not in out
    if body is not None:  # an unknown first name: the 0.4.4 output (all masked) is kept
        assert body in out


def test_two_places_joined_by_and_stay_one_nhs_body():
    text = "He was seen at Sheffield and Manchester NHS Trust last year."
    assert any("Sheffield and Manchester NHS Trust" in p for p in protected(text))


# D3: a company name that ends like a common noun is still a company before "Agreement".
@pytest.mark.parametrize("text, name", [
    ("The Quorvion Logistics Agreement dated 1 May 2026 governs delivery.", "Quorvion"),
    ("Under the Belding Services Agreement the fees are fixed.", "Belding"),
    ("The Marcity Consulting Agreement ended in June.", "Marcity"),
])
def test_company_name_before_a_document_word_is_masked(text, name):
    assert name not in masked(text)


@pytest.mark.parametrize("title", [
    "Professional Services Agreement",
    "Data Processing Agreement",
    "Master Hosting and Support Services Agreement",
])
def test_contract_title_in_title_case_stays_readable(title):
    # D14: the title-case contract title is not a company
    assert title in masked("This " + title + " binds the parties from 1 July 2026.")


# D4: a company followed by an office word is still a company.
@pytest.mark.parametrize("text, name", [
    ("We spoke to the Drennock Systems Director yesterday.", "Drennock"),
    ("The Velmora Data Services Manager approved the change.", "Velmora"),
])
def test_company_before_an_office_word_is_masked(text, name):
    out = masked(text)
    assert name not in out


def test_job_title_still_readable():
    assert "Chief Operating Officer" in masked("The Chief Operating Officer signed the notice.")


# D5: "Convention of", "Protocol for" must not protect a person or a club.
@pytest.mark.parametrize("text, name", [
    ("The Covenant of Ms Clemency Hartwell was witnessed.", "Hartwell"),
    ("The Protocol for Mr Ambrose Kettering's visit was agreed.", "Kettering"),
    ("Convention of Mrs Delia Farrant and Mr Hugo Lisle.", "Farrant"),
])
def test_treaty_word_does_not_protect_a_person(text, name):
    assert name not in masked(text)


def test_club_constitution_is_not_protected():
    assert not any("Quillmoor" in p for p in protected("The Constitution of the Quillmoor Rowing Club applies."))


def test_real_treaty_still_protected():
    text = "Article 8 of the Convention for the Protection of Human Rights and Fundamental Freedoms applies."
    assert any("Convention for the Protection of Human Rights" in p for p in protected(text))


# D6: "Order <year>" must not protect a company name.
@pytest.mark.parametrize("text, name", [
    ("The Halvane Freight Framework Order 2025 was signed.", "Halvane"),
    ("The Orbridge Services Order 2026 applies.", "Orbridge"),
])
def test_order_with_year_does_not_protect_a_company(text, name):
    assert not any(name in p for p in protected(text))


def test_statutory_instrument_order_still_protected():
    text = "The Civil Procedure (Amendment) Order 2026 changed the rules."
    assert any("Civil Procedure (Amendment) Order 2026" in p for p in protected(text))


# D7: a law firm named after a town is not a statute.
@pytest.mark.parametrize("text, name", [
    ("We instructed Durham Employment Law last spring.", "Durham"),
    ("Exeter Family Law acted for the father.", "Exeter"),
])
def test_town_named_law_firm_is_not_a_statute(text, name):
    assert not any(name in p for p in protected(text))


def test_state_statute_named_law_still_protected():
    assert any("New York City Human Rights Law" in p
               for p in protected("Claims arise under the New York City Human Rights Law."))


# D8: party X of a citation must not run back across a sentence.
def test_citation_party_does_not_cross_a_sentence():
    text = ("Plaintiff Irina Volkova sues Dravenport Tools, Inc. Compare Volkova v. Dravenport Tools, Inc., "
            "88 F.4th 7 (3d Cir. 2023).")
    out = masked(text)
    assert "Dravenport" not in out
    assert "88 F.4th 7 (3d Cir. 2023)" in out


# D9: a bare party name of a published case elsewhere in the text is not protected.
def test_bare_party_name_is_not_protected_everywhere():
    text = ("Our client Ashcombe Foods was sued in May. Compare Ruiz v. Ashcombe Foods, Inc., 410 F.3d 9 "
            "(7th Cir. 2005).")
    out = masked(text)
    assert "Ashcombe" not in out
    assert "410 F.3d 9 (7th Cir. 2005)" in out


def test_rule_10_9_short_forms_stay_readable():
    text = ("In Brockwell Mills, Inc. v. Tarrant, 512 U.S. 301 (1994), the claim failed. "
            "Brockwell Mills, 512 U.S. at 305, controls. In Tarrant, the court also said more. "
            "Tarrant, supra, is binding.")
    out = masked(text)
    assert out.count("Brockwell Mills") == 2 and out.count("Tarrant") == 3


# D10: a capital letterhead is a name; a capital heading before a clause line is not.
def test_capital_letterhead_is_masked():
    out = masked("GREEN HILL CONSULTING\n22 Quarry Road\nDear Sir,")
    assert "GREEN HILL" not in out


def test_capital_heading_before_a_clause_is_readable():
    assert "PROFESSIONAL SERVICES" in masked("PROFESSIONAL SERVICES\n4.1 The Supplier shall act with care.")


# D11: "<State> Law Against Discrimination".
@pytest.mark.parametrize("statute", [
    "New Jersey Law Against Discrimination",
    "Washington Law Against Discrimination",
])
def test_law_against_discrimination_is_protected(statute):
    assert statute in masked("The claim is brought under the " + statute + " and common law.")


def test_firm_named_law_with_capital_after_is_still_masked():
    assert not any("Brasklin" in p for p in protected("Brasklin Law Against Fraud Partners advised us."))


# D12: Westlaw and Lexis cites.
@pytest.mark.parametrize("cite", [
    "Corwin v. Pellam Corp., 2021 WL 7654321, at *2 (D. Mass. Mar. 3, 2021)",
    "Corwin v. Pellam Corp., 2020 U.S. Dist. LEXIS 45678 (N.D. Cal. 2020)",
])
def test_westlaw_and_lexis_cites_stay_readable(cite):
    assert "Pellam" in masked("See " + cite + ".")


# D13: a class defined with "collectively".
def test_collective_defined_with_collectively_is_readable():
    text = 'all drivers (collectively, the "Statewide Collective"); the Statewide Collective opted in.'
    assert masked(text).count("Statewide Collective") == 2


# French guard: the review fixes never change French text.
@pytest.mark.parametrize("text", [
    "Entre Mme Odile Ferrand et le Centre Hospitalier de Lyon, un accord a été trouvé.",
    "La Convention de Mme Claire Vasseur et de M. Paul Morel a été signée.",
    "PRESTATIONS DE SERVICES\n4.1 Le Prestataire agit avec soin.",
    "Le Contrat de Prestations Brasklin Conseil du 1er mai 2026 est résilié.",
])
def test_french_text_unchanged_by_the_review_fixes(text, monkeypatch):
    m1 = Masker(MemoryStore(locale="fr"), locale="fr", language="fr", use_ner=False).mask(text).text

    def boom(*a, **k):
        raise AssertionError("English rule called on French text")

    for name in ("_nhs_spans", "_statute_spans", "_citation_spans"):
        monkeypatch.setattr(lc, name, boom)
    m2 = Masker(MemoryStore(locale="fr"), locale="fr", language="fr", use_ner=False).mask(text).text
    assert m1 == m2
