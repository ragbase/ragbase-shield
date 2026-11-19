"""v0.4.5 (legal, kind a): statutes that are not named "Act" stay readable in English. Invented data only.

Rules tested:
- a statute named "Law": the words before "Law" are dictionary words, subject words of statute titles or a
  jurisdiction; "<Surname> Law" and "<Name> Employment Law LLP" are law firms and stay maskable;
- treaties, conventions, charters and constitutions; UK orders with a year; U.S.C. and C.F.R. cites;
  Restatements (The Bluebook rules 12, 14 and 21; legislation.gov.uk titles);
- the short name a text declares right after a statute ('... Act ("ABCA")') is that statute in the whole text;
- French texts never reach these rules (the French path does not call them).
"""
from __future__ import annotations

import pytest

from ragbase_shield.engine import Masker, MemoryStore
from ragbase_shield.engine import locale as lc
from ragbase_shield.engine.normalize import fold, tokens


def protected(text: str) -> list[str]:
    f = fold(text)
    iv = lc.protected_intervals_en(text, f, tokens(f.text))
    return [text[s:e] for s, e in zip(iv._starts, iv._ends)]


def masked(text: str) -> str:
    m = Masker(MemoryStore(locale="en"), locale="en", language="en", use_ner=False)
    return m.mask(text).text


@pytest.mark.parametrize("text, statute", [
    ("The claim arises under the Oregon Wage Collection Law and nothing else.", "Oregon Wage Collection Law"),
    ("She sued under the Vermont Fair Employment Practices Law last year.", "Vermont Fair Employment Practices Law"),
    ("Retaliation is barred by Labor Law § 215 in that state.", "Labor Law"),
    ("The sentence follows Penal Law section 70.", "Penal Law"),
    ("Claims under the New Mexico Minimum Wage Law were added.", "New Mexico Minimum Wage Law"),
    ("Claims under the Rhode Island State Human Rights Law were added.", "Rhode Island State Human Rights Law"),
])
def test_statute_named_law_is_protected(text, statute):
    assert any(statute in p for p in protected(text))
    assert statute in masked(text)


@pytest.mark.parametrize("text, firm", [
    ("We instructed Harlow Law on the appeal.", "Harlow"),
    ("Jordan Law acted for the buyer.", "Jordan"),
    ("Counsel at Brightmoor Employment Law LLP replied.", "Brightmoor"),
    ("Plaintiff Quellbrook Employment Law filed the motion.", "Quellbrook"),
])
def test_law_firm_named_law_is_not_protected(text, firm):
    assert not any(firm in p for p in protected(text))


def test_school_or_firm_named_place_law_is_not_a_statute():
    assert not any("Texas Law" in p for p in protected("Texas Law is a school in Austin."))


def test_law_followed_by_a_firm_word_is_not_a_statute():
    assert not any("Employment Law" in p for p in protected("Ask Employment Law Partners for a quote."))


@pytest.mark.parametrize("text, part", [
    ("The Convention on the Rights of the Child applies.", "Convention on the Rights of the Child"),
    ("He relied on the Oregon Constitution in the brief.", "Oregon Constitution"),
    ("The Treaty on European Union is cited.", "Treaty on European Union"),
    ("The Civil Procedure (Amendment) Order 2026 came into force.", "Civil Procedure (Amendment) Order 2026"),
    ("See 42 U.S.C. § 2000e-2 for the rule.", "42 U.S.C. § 2000e-2"),
    ("See 29 C.F.R. 785.24 for the rule.", "29 C.F.R. 785.24"),
    ("Promissory estoppel follows Restatement (Second) of Contracts § 90.", "Restatement (Second) of Contracts"),
])
def test_other_legal_sources_are_protected(text, part):
    assert any(part in p for p in protected(text))


def test_company_charter_is_not_protected():
    text = "The Charter of Quentavo Holdings Inc. was amended."
    assert "Quentavo" not in masked(text)


def test_order_without_year_is_not_a_statute():
    assert not any("Brasklin" in p for p in protected("The Brasklin Supply Order arrived late."))


def test_declared_statute_short_name_is_protected_in_the_whole_text():
    text = ('The workers sued under the Fair Labor Standards Act ("FLSA") and the Oregon Wage Collection Law '
            '(the "OWCL"). The FLSA claim and the OWCL claim go to trial; the FLSA Collective is certified.')
    got = protected(text)
    assert got.count("FLSA") >= 2 and got.count("OWCL") >= 1
    out = masked(text)
    assert out.count("FLSA") == 3 and out.count("OWCL") == 2


def test_company_short_name_is_not_a_statute_alias():
    text = 'Quentavo Systems, Inc. ("QSI") signed. QSI paid the invoice.'
    assert "QSI" not in protected(text)


def test_french_text_never_calls_the_english_statute_rules(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("English rule called on French text")

    monkeypatch.setattr(lc, "_statute_spans", boom)
    monkeypatch.setattr(lc, "_statute_alias_spans", boom)
    m = Masker(MemoryStore(locale="fr"), locale="fr", language="fr", use_ner=False)
    out = m.mask("La société Brasklin Employment Law SAS a saisi le conseil de prud'hommes de Lyon "
                 "au titre du Code du travail.").text
    assert "Brasklin" not in out
    assert "Code du travail" in out
