"""0.4.5 round 2, group "precis": the generality check. 40 new invented examples of the kinds of this group in forms
that are in none of the development sets: role labels (UK, Scottish, Irish and US captions, criminal and insolvency
labels), court names (High Court divisions, Business and Property Courts, tribunal chambers, Court of Session,
US courts), rule citations (CPR, FPR, RSC, Acts of Sederunt, UK regulations, US federal, state and local rules) and
post-nominal letters (honours, royal colleges, professional bodies).

A fake model "finds" the legal words as a name, the way the real model misreads them. Each example asserts that the
legal words stay readable AND that the real name next to them is masked. Every example fails on the round 1 engine
(45af1d1). Invented data only."""
from __future__ import annotations

import pytest

from ragbase_shield.engine import Masker, MemoryStore
from ragbase_shield.engine import ner as nr


class _Backend:
    name = "callable:r2precis-general"

    def __init__(self, finds):
        self.finds = list(finds)
        self.labels = {"company": "ORG", "person": "PERSON"}
        self.thresholds = {label: 0.4 for label in self.labels}

    def predict(self, chunks):
        out = []
        for ch in chunks:
            spans = []
            for surface, label, score in self.finds:
                i = ch.find(surface)
                while i >= 0:
                    spans.append(nr.NerSpan(i, i + len(surface), label, score))
                    i = ch.find(surface, i + 1)
            out.append(spans)
        return out


def _mask(text, finds):
    m = Masker(MemoryStore(locale="en"), locale="en", language="en", use_ner=False)
    m.use_ner = True
    m._backend = _Backend(finds)
    m._backend_tried = True
    return m.mask(text).text


# (text, model find read as a name, legal words that must stay readable, real name that must be masked)
CASES = [
    # role labels: two roles joined by a hyphen or a slash, counterclaim tails, criminal and insolvency labels
    ("Plaintiff-Appellee Dorran Vesk asks the court to affirm.", "Plaintiff-Appellee", "Plaintiff-Appellee",
     "Dorran Vesk"),
    ("Brief of Defendant-Appellee, filed by Ilsa Marrow for the appellee.", "Defendant-Appellee",
     "Defendant-Appellee", "Ilsa Marrow"),
    ("The Defendant-in-Counterclaim, through counsel Petra Volk, denies the allegations.",
     "Defendant-in-Counterclaim", "Defendant-in-Counterclaim", "Petra Volk"),
    ("The Intervening Party filed a statement; Wystan Pole signed it.", "Intervening Party", "Intervening Party",
     "Wystan Pole"),
    ("The Prosecution called Lorcan Dayle as its first witness.", "Prosecution", "The Prosecution", "Lorcan Dayle"),
    ("The Procurator Fiscal moved the sheriff to adjourn; Isla Venn objected.", "Procurator Fiscal",
     "Procurator Fiscal", "Isla Venn"),
    ("Counterclaim-Plaintiff Ansel Brook moves to strike.", "Counterclaim-Plaintiff", "Counterclaim-Plaintiff",
     "Ansel Brook"),
    ("The Administrative Receiver, Hamish Toller, sold the stock.", "Administrative Receiver",
     "Administrative Receiver", "Hamish Toller"),
    ("The Defence served the report of Nolwen Barr late.", "Defence", "The Defence", "Nolwen Barr"),
    ("The Trustee in Bankruptcy, Calla Wyke, claims the house.", "Trustee in Bankruptcy", "Trustee in Bankruptcy",
     "Calla Wyke"),
    ("The Provisional Liquidator, Orrin Tasker, took control.", "Provisional Liquidator", "Provisional Liquidator",
     "Orrin Tasker"),
    ("Counterclaim-Defendant Velma Strand answers.", "Counterclaim-Defendant", "Counterclaim-Defendant",
     "Velma Strand"),
    ("Plaintiff/Counter-Defendant Ruari Fenn replies.", "Plaintiff/Counter-Defendant",
     "Plaintiff/Counter-Defendant", "Ruari Fenn"),
    ("The Petitioning Creditor, Lysander Coombe, attended.", "Petitioning Creditor", "Petitioning Creditor",
     "Lysander Coombe"),
    ("Intervening Parties and Bellamy Rook made submissions.", "Intervening Parties", "Intervening Parties",
     "Bellamy Rook"),
    ("Office-holder: Wendeline Crane, appointed 2 May.", "Office-holder", "Office-holder", "Wendeline Crane"),
    # court names and their words found alone
    ("Fed. R. Evid. 1006 summary prepared by Ione Gask.", "Fed. R. Evid.", "Fed. R. Evid. 1006", "Ione Gask"),
    ("Head of King's Bench work: Ysolde Carrow.", "King's Bench", "King's Bench", "Ysolde Carrow"),
    ("Our Mercantile team, led by Fergal Imrie, advised.", "Mercantile", "Mercantile", "Fergal Imrie"),
    ("Youth work: Fergal Imrie leads it.", "Youth", "Youth", "Fergal Imrie"),
    # rule citations
    ("The motion relies on F.R.C.P. 26(b)(1); Teodor Lusk objects.", "F.R.C.P.", "F.R.C.P. 26(b)(1)",
     "Teodor Lusk"),
    ("Leave was sought under Ord. 53 by Cathal Brune.", "Ord.", "Ord. 53", "Cathal Brune"),
    ("Certiorari is governed by Sup. Ct. R. 10; Delphine Arkwright petitions.", "Sup. Ct. R.", "Sup. Ct. R. 10",
     "Delphine Arkwright"),
    ("Bankruptcy court: N.Y. C.P.L.R. 5222(b) restraint served on Osmund Treleaven.", "C.P.L.R.",
     "C.P.L.R. 5222(b)", "Osmund Treleaven"),
    ("The Act of Sederunt (Simple Procedure) 2016 applies to the claim of Euan Daskel.", "Sederunt",
     "Act of Sederunt", "Euan Daskel"),
    ("Act of Adjournal (Criminal Procedure Rules) 1996, rule 4.1, applies to Ewart Lindqvist.", "Adjournal",
     "Act of Adjournal", "Ewart Lindqvist"),
    ("Pa. R.C.P. No. 1035.2 sets the test for Linnet Grenfell-Ayre.", "R.C.P.", "R.C.P. No. 1035.2",
     "Linnet Grenfell-Ayre"),
    ("Fed.R.App.P. 4(a)(1)(A) sets the time for Sefton Rusk.", "Fed.R.App.P.", "Fed.R.App.P. 4(a)(1)(A)",
     "Sefton Rusk"),
    # post-nominal letters
    ("The certificate was signed by Rowan Stagg CBE.", "Rowan Stagg CBE", "CBE", "Stagg"),
    ("Report of Dr Ilona Fairweather FRCR on the scans.", "Ilona Fairweather FRCR", "FRCR", "Fairweather"),
    ("Valuation by Gideon Ashcombe, MRCVS, of the herd.", "Gideon Ashcombe, MRCVS", "MRCVS", "Ashcombe"),
    ("Opinion of Sir Torquil Vane KBE, sitting as arbitrator.", "Sir Torquil Vane KBE", "KBE", "Torquil"),
    ("Tax advice from Philippa Rendle, CTA, dated 4 March.", "Philippa Rendle, CTA", "CTA", "Rendle"),
    ("The account was prepared by Anwen Corsley FCMA.", "Anwen Corsley FCMA", "FCMA", "Corsley"),
    ("Statement of Magnus Ellery OBE DL in support.", "Magnus Ellery OBE DL", "OBE DL", "Ellery"),
    ("Letter from Bertil Saxby FRCOG to the court.", "Bertil Saxby FRCOG", "FRCOG", "Saxby"),
    ("Engineer's note by Cressida Holm FREng.", "Cressida Holm FREng", "FREng", "Holm"),
    ("Signed: Odile Pruett ACII, broker.", "Odile Pruett ACII", "ACII", "Pruett"),
    ("Witness: Lachlan Bewes JP.", "Lachlan Bewes JP", "JP", "Bewes"),
    ("Report by Gwilym Arn FRCPath.", "Gwilym Arn FRCPath", "FRCPath", "Gwilym"),
]

# forms a rule of another group masks (the Rapide path): none today; add them here as strict xfail with the reason
KNOWN_MISSES: set[int] = set()


def _params():
    out = []
    for i, case in enumerate(CASES):
        marks = [pytest.mark.xfail(strict=True, reason="rule path of another group")] if i in KNOWN_MISSES else []
        out.append(pytest.param(*case, marks=marks, id="case%02d" % i))
    return out


def test_forty_new_examples():
    assert len(CASES) == 40


@pytest.mark.parametrize("text,find,keep,name", _params())
def test_example(text, find, keep, name):
    if name in find:  # a post-nominal example: the model reads the letters into the person's name
        finds = [(find, "person", 0.95)]
    else:
        finds = [(find, "company", 0.8), (name, "person", 0.95)]
    out = _mask(text, finds)
    assert keep in out, out
    assert name not in out, out
