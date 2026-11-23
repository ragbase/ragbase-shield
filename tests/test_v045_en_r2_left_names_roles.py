"""0.4.5 round 2 close-out (persons and organisations), point N3: a party role or an office-holder written before a
company stays readable; only the company is masked. Before, the company rules walked back over the role and took
it into the company name ("Defendants/COMPANY_A LLC" for "Defendants/Counter-Plaintiffs <X> LLC", "The COMPANY_A
Ltd" for "The Liquidators of <X> Ltd"): legal words changed.

General rule: the insolvency office-holders of the Insolvency (England and Wales) Rules 2016 and the US Bankruptcy
Code (liquidator, administrator, receiver, trustee, nominee, supervisor, examiner...) and the party roles of the
lists, in the plural or as compounds ("Counter-Plaintiffs", "Plaintiff-Appellee"), end the walk back over a company
name before "of" or as a caption. A single office word may start a company name ("Trustee Savings Ltd"): it stays
in the name when no "of" follows it. Invented names only.
"""
from __future__ import annotations

import pytest

from ragbase_shield.engine import Masker, MemoryStore


def _mask(text: str, lang: str = "en") -> str:
    return Masker(MemoryStore(locale=lang), locale=lang, use_ner=False).mask(text).text


@pytest.mark.parametrize("text, role, company", [
    ("Defendants/Counter-Plaintiffs Vellmore Haulage LLC filed the motion.", "Defendants/Counter-Plaintiffs ",
     "Vellmore"),
    ("The Liquidators of Corrigan Pumps Ltd wrote to the court.", "The Liquidators of ", "Corrigan"),
    ("The Joint Administrators of Tarrow Retail plc rejected the claim.", "Joint Administrators of ", "Tarrow"),
    ("Notice from the Administrator of Quillfen Foods Ltd.", "the Administrator of ", "Quillfen"),
    ("The Receivers of Stanningley Mills Ltd sold the site.", "The Receivers of ", "Stanningley"),
    ("Plaintiff-Appellee Harbinger Freight Inc. responds.", "Plaintiff-Appellee ", "Harbinger"),
    ("The Trustee in Bankruptcy of Ormond Vale Ltd objects.", "The Trustee in Bankruptcy of ", "Ormond"),
    ("The Provisional Liquidator of Kellbrook Glass Limited applied.", "Provisional Liquidator of ", "Kellbrook"),
])
def test_role_before_a_company_stays_readable(text, role, company):
    out = _mask(text)
    assert role in out, out
    assert company not in out, out


def test_company_whose_name_starts_with_an_office_word_stays_whole():
    out = _mask("Trustee Savings Ltd and Executor Wealth Partners LLP signed the deed.")
    assert "Trustee" not in out and "Executor" not in out, out


def test_role_alone_and_party_names_unchanged():
    out = _mask("The Defendants deny the claim. Harbinger Freight Inc. is the First Defendant.")
    assert "The Defendants deny" in out and "First Defendant" in out, out
    assert "Harbinger" not in out, out


def test_french_company_after_a_role_is_not_touched():
    out = _mask("Le liquidateur de la société Corvelle Industries SAS a écrit au tribunal.", lang="fr")
    assert "Le liquidateur de la société" in out and "Corvelle" not in out, out


@pytest.mark.parametrize("text, words", [
    ("Dr Quilla Marrow-Fenwick of Marrow Fenwick Consulting Engineers LLP inspected the beams.",
     ("Marrow", "Fenwick", "Consulting", "Engineers")),
    ("It may be served through its registered agent, Bellmont Registered Agents, Inc., in Dallas.",
     ("Bellmont", "Registered", "Agents")),
    ("The valuation came from Trescothick Pike Chartered Surveyors LLP on 4 May 2026.",
     ("Trescothick", "Pike", "Surveyors")),
    ("Our client instructed Quennock Lyle Architects Ltd for the extension.", ("Quennock", "Lyle", "Architects")),
])
def test_a_profession_in_the_plural_stays_in_the_company_name(text, words):
    # repair of N3 (gate run of the close-out): only party roles and office-holders end the walk back
    out = _mask(text)
    for w in words:
        assert w not in out, out
