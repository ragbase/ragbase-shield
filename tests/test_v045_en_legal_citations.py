"""v0.4.5 (legal, kind c): published case citations stay readable in English. Invented case names and invented
report pages only.

Rules tested (The Bluebook rule 10, OSCOLA 2.1 to 2.3):
- "X v Y" or "X v. Y" followed by a US reporter cite with its year parenthetical, a UK neutral citation or a UK
  law report is published law: both parties stay readable, also a party with a legal form or a party that is a
  first name;
- the short forms the same text uses later stay readable: "X v Y" again anywhere, a party name alone only in
  the shapes of The Bluebook rule 10.9 ("Garrowby, 512 U.S. at 305", "Garrowby, supra", "In Garrowby, the court");
- a party name written alone elsewhere ("Our client Garrowby Mills was sued") is a party of the file: it stays
  maskable, inside the citation too;
- the title of the client's own matter (no report, a claim number, a date) stays maskable;
- a party that the same text names outside the citation with a legal form or a courtesy title is a party of the
  file: it stays maskable inside the citation too;
- French texts never reach this rule.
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
    return Masker(MemoryStore(locale="en"), locale="en", language="en", use_ner=False).mask(text).text


@pytest.mark.parametrize("citation", [
    "Pellworth Mills, Inc. v. Garrowby, 512 U.S. 301 (1994)",
    "Ostrander Supply Co. v. Tamsworth Freight Corp., 134 S.W.3d 777 (Tex. 2004)",
    "Ormsby v. Q.R.T. Hous. Auth., 77 A.D.3d 410 (2d Dep't 2011)",
    "Daniel v. Brightwater Logistics LLC, 901 F.3d 55, 61 (7th Cir. 2018)",
    "Arkwell v Fenmoor Ltd [2019] UKSC 41",
    "Caldmere Estates plc v Tollin [1998] 2 AC 117",
    "Wilhelmina v Strandmore [2003] EWCA Civ 1234",
    "Dunmore v Strand (1871) 6 QB 220",
])
def test_published_citation_stays_whole(citation):
    text = "As the court explained in " + citation + ", the point is settled."
    assert any(citation in p for p in protected(text))
    assert citation in masked(text)


def test_short_forms_in_the_same_text_stay_readable():
    text = ("In Pellworth Mills, Inc. v. Garrowby, 512 U.S. 301 (1994), the claim failed. "
            "Pellworth Mills, 512 U.S. at 305, is binding here. See also Dunmore v Strand (1871) 6 QB 220; "
            "Dunmore v Strand was later doubted.")
    out = masked(text)
    assert out.count("Pellworth Mills") == 2 and out.count("Dunmore v Strand") == 2


@pytest.mark.parametrize("text, name", [
    ("Alaric Pennyfeather v Briony Quellwater, Claim No. KB-2026-999999, is listed for trial.", "Quellwater"),
    ("Quellbrook Ltd v Varga, 12 March 2026 (2026) was settled.", "Quellbrook"),
    ("Brasklin Holdings Ltd v Odell is listed on 4 May.", "Brasklin"),
])
def test_own_matter_title_without_report_stays_maskable(text, name):
    assert not any(name in p for p in protected(text))


def test_party_of_the_file_is_masked_inside_its_own_reported_case():
    text = ("Brasklin Holdings LLC v. Ostrander Supply Co., 134 S.W.3d 777 (Tex. 2004). "
            "Our client Brasklin Holdings LLC disagrees.")
    out = masked(text)
    assert "Brasklin" not in out
    assert "Ostrander Supply Co., 134 S.W.3d 777 (Tex. 2004)" in out


def test_person_named_like_a_cited_party_is_masked_but_the_citation_stays():
    # 0.4.5 round 2 (refs): a citation names a person by the surname alone (The Bluebook 10.2.1(g), OSCOLA
    # 2.1.1), so the same surname in the file is no proof that it is the same person: the citation of a published
    # case stays whole, the person of the file is masked where the file names him.
    text = "Halvorsen v Pike [2026] EWHC 9999 (KB) was decided long ago; our witness is Mr Halvorsen."
    out = masked(text)
    assert "Halvorsen v Pike [2026] EWHC 9999 (KB)" in out and "Mr Halvorsen" not in out


def test_dossier_company_is_masked_inside_a_citation():
    m = Masker(MemoryStore(locale="en"), locale="en", language="en", use_ner=False)
    m.mask("Our client is Tamsworth Freight Corp. of Dallas.")
    out = m.mask("See Ostrander Supply Co. v. Tamsworth Freight Corp., 134 S.W.3d 777 (Tex. 2004).").text
    assert "Tamsworth" not in out and "Ostrander" in out


def test_v_without_citation_is_not_protected():
    assert protected("Exhibit 4 v Exhibit 5 shows the change.") == []


def test_long_text_with_many_v_is_fast():
    import time
    text = ("Quellbrook Holdings Ltd v Varga and Partners and Others " * 400) + "end."
    t = time.perf_counter()
    protected(text)
    assert time.perf_counter() - t < 2.0


def test_thousand_distinct_citations_are_fast():
    """1,000 distinct invented cites in about 200,000 characters: one pass, not one scan per party."""
    import time
    parts = []
    for i in range(1000):
        parts.append("The panel weighed the record and the duty owed at length in note %d of this memo. " % i)
        parts.append("See Arlow%d Quarry v. Benthe%d Mills, Inc., %d F.3d %d (2d Cir. %d). " % (
            i, i, i % 900 + 1, i % 990 + 1, 1990 + i % 30))
    text = "".join(parts)
    assert 150_000 < len(text) < 260_000
    t = time.perf_counter()
    spans = protected(text)
    assert time.perf_counter() - t < 2.0
    assert "Arlow999 Quarry v. Benthe999 Mills, Inc., 100 F.3d 10 (2d Cir. 1999)" in " ".join(spans)


def test_french_text_never_calls_the_citation_rule(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("English rule called on French text")

    monkeypatch.setattr(lc, "_citation_spans", boom)
    m = Masker(MemoryStore(locale="fr"), locale="fr", language="fr", use_ner=False)
    out = m.mask("Dans l'affaire Société Brasklin SAS c. Mme Odile Ferrand, la cour d'appel de Lyon a statué "
                 "le 3 mai 2024 (Cass. soc., 3 mai 2024, n° 22-12.345).").text
    assert "Ferrand" not in out
