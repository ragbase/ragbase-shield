"""0.4.5 round 2 (refs, L4): published case citations stay readable as a whole. Invented case names and invented
report pages only.

Rules (The Bluebook rules 10.2, 10.3.1, 10.7; OSCOLA 2.1 to 2.3; California Style Manual 1.1; Scottish report
series):
- a party name may hold a bracketed part, a series number, a name that starts with "@" or a lower-case letter;
- "In re X", "Ex parte X", "Re X", "Matter of X" with a report is a cited case;
- parallel cites and history after the year inside the parenthetical;
- the year in brackets before an old English Law Report or a California official report;
- Scottish reports with the year not in brackets ("1994 SC (HL) 77", "1998 SLT 1001");
- a party cited by a surname alone stays readable even when the file has a person of that surname;
- French texts never reach these rules.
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


def masked(text: str, lang: str = "en") -> str:
    return Masker(MemoryStore(locale=lang), locale=lang, language=lang, use_ner=False).mask(text).text


@pytest.mark.parametrize("citation", [
    "Harlow Brickworks (Midlands) Ltd v Penrose [1981] ICR 221",
    "@Home Lettings (Glasgow) Ltd v Quarrier Estates Ltd [2019] CSOH 44",
    "Ardmore Mills Ltd v Kelso Land (Paisley) Ltd 1994 SC (HL) 77",
    "Brenlow Ltd v Askew (No 2) [2012] EWCA Civ 88",
    "Tarrant Holdings Ltd v Cowie 1998 SLT 1001",
    "Parker v Felgate (1883) LR 8 PD 171",
    "Teague v. Wells Fargo Bank, N.A. (2014) 225 Cal.App.4th 1102",
    "H.R. Delacroix Lumber Co. v. Western Indemnity Co., 22 S.W.2d 611 (Tex. Comm'n App. 1930, holding approved)",
    "Ortega v. Brinley Freight Co., 301 S.W.3d 77 (Tex. App.—Houston [14th Dist.] 2009, pet. denied)",
    "Fenwick v. Ostrow, 344 U.S. 101, 73 S. Ct. 212 (1952)",
    "eDelmar Inc. v. Roscoe, 88 F.4th 512 (9th Cir. 2023)",
])
def test_citation_stays_whole(citation):
    text = "The point was decided in " + citation + ", and we rely on it for Mr Jasper Quintanilla."
    assert any(citation in p for p in protected(text)), protected(text)
    out = masked(text)
    assert citation in out
    assert "Quintanilla" not in out


@pytest.mark.parametrize("citation", [
    "In re Hartwell Casualty Co., 633 S.W.3d 120 (Tex. 2022)",
    "Ex parte Ollardson, 12 So. 3d 401 (Ala. 2009)",
    "Re Brantmoor Textiles Ltd [2005] UKHL 41",
    "Matter of Quillon Estates, 77 A.D.3d 410 (2d Dep't 2010)",
])
def test_procedural_phrase_citation_stays_whole(citation):
    text = "See " + citation + " (orig. proceeding), which binds Ms. Delia Okafor."
    out = masked(text)
    assert citation in out and "Okafor" not in out


def test_surname_party_stays_readable_beside_a_witness_of_that_name():
    text = ("The test is in Banner v Goodwright (1868) LR 3 QB 410. The witness Mr Hollis Banner is no relation. "
            "Mr Banner will attend.")
    out = masked(text)
    assert "Banner v Goodwright (1868) LR 3 QB 410" in out
    assert "Hollis" not in out and "Mr Banner" not in out


def test_company_party_of_the_file_is_still_masked_inside_its_own_case():
    text = ("Brasklin Holdings LLC v. Ostrander Supply Co., 134 S.W.3d 777 (Tex. 2004). "
            "Our client Brasklin Holdings LLC disagrees.")
    out = masked(text)
    assert "Brasklin" not in out


@pytest.mark.parametrize("text", [
    "In re the sale of the Premises, the buyer pays the deposit.",
    "Re: Kelvin Marsh, invoice of 4 May 2026.",
    "Ex parte hearing listed for 12 May 2026 before the judge.",
    "Matter of Tobias Fenwick: notes of the call of 3 June.",
])
def test_procedural_phrase_without_report_is_not_protected(text):
    assert protected(text) == [] or not any("Fenwick" in p or "Marsh" in p for p in protected(text))


def test_bracket_party_without_report_is_not_protected():
    text = "Harlow Brickworks (Midlands) Ltd v Penrose is listed for a hearing on 4 May."
    assert not any("Penrose" in p for p in protected(text))


def test_french_text_is_unchanged_by_the_citation_rules(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("English rule called on French text")

    monkeypatch.setattr(lc, "_party_then_cite", boom)
    out = masked("Dans l'affaire Société Brasklin SAS c. Mme Odile Ferrand (Cass. soc., 3 mai 2024, n° 22-12.345), "
                 "la cour a statué. In re Ferrand.", lang="fr")
    assert "Ferrand" not in out


def test_many_procedural_phrases_are_fast():
    import time
    text = ("In re Quellbrook Holdings Ltd and Partners and Others " * 400) + "end."
    t = time.perf_counter()
    protected(text)
    assert time.perf_counter() - t < 2.0
