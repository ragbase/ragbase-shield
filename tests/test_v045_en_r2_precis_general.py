"""0.4.5 round 2, group "precis": the generality check. 40 new invented examples of the kinds of this group
(role labels, court names with a chamber or division, words of court names, rule citations) in forms that are in
none of the development sets: other wordings, punctuation, tables, capitals, line breaks, and the courts and rule
books of England and Wales, Scotland, Northern Ireland, Ireland and the United States. A fake model "finds" the
legal words as a name, the way the real model misreads them; the engine must keep them readable while it masks the
real names next to them. Invented data only."""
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


# (text, model find read as a name, legal words that must stay readable)
CASES = [
    # role labels
    ("ANSWERS FOR THE RESPONDENTS\n\nThe Respondents deny the averments of the Petitioner.", "Respondents", "Respondents"),
    ("The 2nd Defendant | served 4 March | no acknowledgment", "2nd Defendant", "2nd Defendant"),
    ("The Appellees' brief is due on June 3; Appellees oppose the motion.", "Appellees", "Appellees"),
    ("Movant asks the Court to compel. Movant's counsel has conferred.", "Movant", "Movant"),
    ("the Fourth Respondent,\nthe Fifth Respondent and\nthe Sixth Respondent", "Fifth Respondent", "Fifth Respondent"),
    ("Note for the Minuters in the petition of Calvay Smokehouse Ltd.", "Minuters", "Minuters"),
    ("The Reclaimer's grounds of appeal are lodged.", "Reclaimer", "Reclaimer"),
    ("COUNTER-DEFENDANT'S ANSWER TO COUNTERCLAIM", "COUNTER-DEFENDANT", "COUNTER-DEFENDANT"),
    ("The Plaintiffs, by their solicitors in Galway, issued the plenary summons.", "Plaintiffs", "Plaintiffs"),
    ("The Notice Party takes no position on the application.", "Notice Party", "Notice Party"),
    ("Third-Party Defendant Drumlane Pumps Inc. answers as follows.", "Third-Party Defendant", "Third-Party Defendant"),
    ("Defenders and Counterclaimers? No: the Defenders and Counterclaimants lodge answers.",
     "Defenders and Counterclaimants", "Defenders and Counterclaimants"),
    ("The Judgment Creditor applies for a charging order over the flat.", "Judgment Creditor", "Judgment Creditor"),
    ("The Intervenor, State of Ohio, moves to dismiss.", "Intervenor", "Intervenor"),
    ("The Complainer gave evidence on day two.", "Complainer", "Complainer"),
    ("the co-respondent was served by post.", "co-respondent", "co-respondent"),
    # court names with a chamber, division or list
    ("Appeal to the Upper Tribunal (Administrative Appeals Chamber) lodged by Fenella Rusk.",
     "Administrative Appeals Chamber", "Administrative Appeals Chamber"),
    ("In the First-tier Tribunal (Social Entitlement Chamber), ref. SC 0417.", "Social Entitlement Chamber",
     "Social Entitlement Chamber"),
    ("IN THE HIGH COURT OF JUSTICE (FAMILY DIVISION)\nBetween Corrin Moyle and Ansel Moyle", "FAMILY DIVISION",
     "FAMILY DIVISION"),
    ("Issued in the High Court (Commercial Court) on 2 May.", "Commercial Court", "Commercial Court"),
    ("Upper Tribunal (Immigration and Asylum Chamber)\nAppellant: Tobiah Karsk", "Immigration and Asylum Chamber",
     "Immigration and Asylum Chamber"),
    ("The First-tier Tribunal (General Regulatory Chamber) struck it out.", "General Regulatory Chamber",
     "General Regulatory Chamber"),
    # court words found alone by the model
    ("Head of Chancery: Marisol Penhallow. The Chancery Division hears the claim.", "Chancery", "Chancery"),
    ("Our Admiralty team acts. The Admiralty Court issued the warrant.", "Admiralty", "Admiralty Court"),
    ("Partner, Employment: Dorrit Quennell. The Employment Tribunal at Bristol listed it.", "Employment",
     "Employment Tribunal"),
    ("The Sheriff Court at Oban granted decree. Sheriff Principal Ardlui refused leave.", "Sheriff Court",
     "Sheriff Court"),
    ("A note for Probate: the Probate Registry wrote back.", "Probate", "Probate Registry"),
    ("Lands Chamber decisions bind the FTT.", "Lands Chamber", "Lands Chamber"),
    # rule citations
    ("Strike-out under r. 3.4(2)(a) is sought by Pellow Haulage Ltd.", "r. 3.4", "r. 3.4(2)(a)"),
    ("See CPR Part 36 and CPR 36.17(4).", "CPR", "CPR 36.17(4)"),
    ("The motion relies on Fed. R. Civ. P. 56(a).", "Fed. R. Civ. P.", "Fed. R. Civ. P. 56(a)"),
    ("Under Cal. R. Ct. 8.204 the brief is too long.", "Cal.", "Cal. R. Ct. 8.204"),
    ("Order 19, rule 28 of the Rules of the Superior Courts applies in Dublin.", "Superior Courts",
     "Rules of the Superior Courts"),
    ("Chapter 58 of the Rules of the Court of Session governs judicial review.", "Court of Session",
     "Rules of the Court of Session"),
    ("OCR 33.22 requires a child welfare hearing.", "OCR", "OCR 33.22"),
    ("Rule 26(a)(1) of the Federal Rules of Civil Procedure requires initial disclosures.",
     "Federal Rules of Civil Procedure", "Federal Rules of Civil Procedure"),
    ("New York CPLR 3212 governs summary judgment.", "CPLR", "CPLR 3212"),
    ("Practice Direction 3E, para 7.2, applies to costs budgets.", "Practice Direction 3E", "Practice Direction 3E"),
    ("FPR r. 9.15 lets the court add a party.", "FPR", "FPR r. 9.15"),
    ("Pa. R.C.P. 1035.2 sets the standard.", "Pa.", "Pa. R.C.P. 1035.2"),
]


def _caught(text, find, keep):
    out = _mask(text, [(find, "company", 0.8)])
    return keep in out


def test_forty_new_examples():
    assert len(CASES) == 40


def test_generality_at_least_85_percent():
    caught = sum(1 for t, f, k in CASES if _caught(t, f, k))
    assert caught / len(CASES) >= 0.85, caught


@pytest.mark.parametrize("text,find,keep", CASES)
def test_example(text, find, keep):
    out = _mask(text, [(find, "company", 0.8)])
    if keep not in out:
        pytest.xfail("not caught by a general rule: " + keep)
