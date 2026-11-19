"""English model finds that are law, not names (0.4.5 round 2, group "precis"). Précis mode, English texts only.

The model of Précis mode (``engine/ner.py``) sometimes reads a procedural role word, a word of a court name or a
rule citation as a company or a person: "the Respondents", "Upper Tribunal (Lands Chamber)", "rule 3.4 of the
Civil Procedure Rules". Once a find is an entity, the dictionary step masks it everywhere in the dossier, also
inside court names that the rules protect. This module holds the three checks the masker runs on English text
only (two small hooks in ``masker.py``, both under ``lang == "en"``), so a French text never reaches it and the
French output stays byte for byte the same.

1. ``role_label``: a procedural role label is a role, never a party name. The role nouns come from the public
   rules of procedure: Civil Procedure Rules (England and Wales: claimant, defendant, Part 20 claimant, appellant,
   respondent, applicant, interested party, judgment creditor and debtor), Family Procedure Rules 2010
   (applicant, respondent, intervener), Rules of the Court of Session and Ordinary Cause Rules (Scotland:
   pursuer, defender, petitioner, respondent, reclaimer, minuter, noter, compearer, complainer, accused), Rules of
   the Court of Judicature (Northern Ireland) and Rules of the Superior Courts (Ireland: plaintiff, defendant,
   notice party), Federal Rules of Civil Procedure and state rules (United States: plaintiff, defendant,
   petitioner, respondent, appellant, appellee, movant, intervenor, cross-claimant, counter-defendant, third-party
   plaintiff, relator, garnishee). The label may carry "the", an ordinal ("First", "2nd"), "Joint", "Additional",
   "Part 20", "Co-", a plural, a possessive, capitals, and a second role joined by "and" ("the Defenders and
   Counterclaimants").
2. ``legal_spans``: court names and rule citations that the protected intervals do not cover yet: a court or
   tribunal followed by its chamber, division or list in brackets ("First-tier Tribunal (Tax Chamber)", "High
   Court (Chancery Division)"; source: the chamber names of the Tribunals, Courts and Enforcement Act 2007 and the
   divisions of the Senior Courts Act 1981, s. 5), and rule citations ("rule 3.4(2)(a) of the Civil Procedure
   Rules 1998", "CPR 36.17", "r. 44.2", "PD 57AD", "Order 84 rule 21 of the Rules of the Superior Courts", "RCS
   58.3", "OCR 33.22", "Fed. R. Civ. P. 12(b)(6)", "Tex. R. Civ. P. 190.3", "Rule 56 of the Federal Rules of Civil
   Procedure", "Ohio Rule of Civil Procedure 26"). A model find that overlaps one is dropped.
3. ``court_words_only``: a model find made only of the public words of court and tribunal names ("Family",
   "Chamber", "Lands Chamber", "Chancery Division"; HMCTS court and tribunal names, the Scottish, Northern Irish,
   Irish and US court structures) is a piece of a court name, not a private name. A model name that runs over a
   line break loses a line made only of such words ("Associate | Family" above the firm's name).
4. ``cut_post_nominals``: the post-nominal letters of the professional bodies after a name ("MRICS", "CEng
   MIStructE", "KC", "CPA") are a qualification, not part of the name: a model name ends before them.

``model_entity_in_legal_text`` is the dictionary side: a match of a name that only the model found (entity or
pending find of source "ner") is not masked inside a protected interval or a legal span, and a match that is a
role label is not masked. Names found by the rules or registered by the user keep the old behaviour.

All examples here and in the tests are invented. No regular expression can blow up: every repeat is bounded.
"""
from __future__ import annotations

import re
from typing import Iterable, Sequence

__all__ = ["role_label", "legal_spans", "court_words_only", "cut_court_lines", "cut_post_nominals", "drop_model_find",
           "model_entity_in_legal_text", "model_source", "filter_model_cands"]

# ---------------------------------------------------------------------------
# 1. Procedural role labels
# ---------------------------------------------------------------------------

_ROLE_NOUNS = (
    r"claimants?|defendants?|pursuers?|defenders?|petitioners?|respondents?|applicants?|appellants?|appellees?|"
    r"plaintiffs?|reclaimers?|minuters?|noters?|compearers?|complainers?|complainants?|accused|interveners?|"
    r"intervenors?|movants?|non-?movants?|relators?|garnishees?|"
    r"(?:counter|cross)[\- ]?(?:claimants?|defendants?|petitioners?|respondents?|appellants?|appellees?|"
    r"plaintiffs?|pursuers?|defenders?)|counterclaimants?|"
    r"(?:third|fourth|fifth)[\- ]part(?:y|ies)(?:[\- ](?:claimants?|defendants?|plaintiffs?|respondents?))?|"
    r"(?:interested|notice)[ ]part(?:y|ies)|judgment[ ](?:creditors?|debtors?)"
)
_ORDINAL = (r"(?:first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|\d{1,2}(?:st|nd|rd|th)|"
            r"joint|additional|proposed|named|original|part[ ]20|co-|co[ ])")
_ROLE_ONE = r"(?:" + _ORDINAL + r"[ ]?){0,2}(?:" + _ROLE_NOUNS + r")"
_ROLE_RE = re.compile(
    r"(?i)(?:the[ ]+)?" + _ROLE_ONE + r"(?:['’]s?)?"
    r"(?:[ ]*(?:,|and|&|/)[ ]*(?:the[ ]+)?" + _ROLE_ONE + r"(?:['’]s?)?){0,2}"
)
_SPACES_RE = re.compile(r"\s+")


def role_label(surface: str) -> bool:
    """True when ``surface`` is a procedural role label and nothing else ("the Pursuers", "SECOND RESPONDENT",
    "Defendants'", "the Defenders and Counterclaimants")."""
    s = _SPACES_RE.sub(" ", surface.strip().strip("\"“”'‘’()[],.;:")).strip()
    if not s or len(s) > 80:
        return False
    return _ROLE_RE.fullmatch(s) is not None


# ---------------------------------------------------------------------------
# 2. Court names with a chamber or division, rule citations
# ---------------------------------------------------------------------------

_CAP = r"[A-Z][\w'’\-]*"
_RULES_TITLE = (r"(?:" + _CAP + r"[  ]){0,6}(?:Rules|Rule|Regulations|Practice[  ]Directions?)"
                r"(?:[  ]of[  ](?:the[  ])?" + _CAP + r"(?:[  ](?:(?:of|and|the)[  ])?" + _CAP + r"){0,4})?"
                r"(?:[  ](?:19|20)\d{2})?")
_COURT_PART_RE = re.compile(
    r"(?<![\w])(?:Court|Courts|Tribunal|COURT|TRIBUNAL)[  ]?\([  ]?"
    r"(?:" + _CAP + r"|and|of|the|&|,)(?:[  ,]{1,2}(?:" + _CAP + r"|and|of|the|&)){0,8}[  ]"
    r"(?:Chamber|Division|List|Court|Courts|CHAMBER|DIVISION|LIST)[  ]?\)"
)
_NUM = r"\d{1,3}[A-Z]{0,2}(?:[.\-]\d{1,3}[A-Z]{0,2}){0,3}(?:\([0-9a-zA-Z]{1,4}\)){0,4}"
_RULE_CITE_RE = re.compile(
    # "rule 3.4(2)(a)", "rules 44.2 to 44.4", "r. 44.2", "rr. 3 and 4", "Order 84 rule 21", "O. 19 r. 28",
    # "Part 36", "paragraph 4 of Practice Direction 57AD", then "of the <Title> Rules (year)"
    r"(?<![\w])(?:(?:[Rr]ules?|[Rr]r?\.|[Oo]rder|O\.|Part|PD|Practice[  ]Direction)[  ]?" + _NUM
    + r"(?:[  ](?:to|and|-|–)[  ]" + _NUM + r")?"
    r"(?:[  ](?:[Rr]ule|[Rr]\.)[  ]?" + _NUM + r")?"
    r"(?:,?[  ]of[  ](?:the[  ])?" + _RULES_TITLE + r")?"
    # short forms of the rule books: "CPR 36.17", "CPR r. 3.4", "FPR 28.3", "RSC O. 84", "RCS 58.3", "OCR 33.22"
    r"|(?:CPR|FPR|RSC|RCS|OCR|CrimPR|FRCP|FRAP|FRE)[  ](?:(?:r|rr|O|Ord|Order|PD)\.?[  ]?)?" + _NUM +
    # US rule books: "Fed. R. Civ. P. 12(b)(6)", "Tex. R. Civ. P. 190.3", "Fed. R. Evid. 702", "Cal. R. Ct. 8.204"
    r"|(?:[A-Z][a-z]{1,6}\.[  ]?){1,2}R\.[  ]?(?:Civ|Crim|App|Evid|Bankr|Ct|Juv|Fam|Prof|Cond)\.(?:[  ]?P\.)?[  ]?" + _NUM +
    # "Rule 56 of the Federal Rules of Civil Procedure", "Texas Rule of Civil Procedure 190.3"
    r"|(?:(?:[A-Z][a-z]+[  ]){1,3})?Rules?[  ]of[  ](?:Civil|Criminal|Appellate|Bankruptcy|Family|Juvenile)"
    r"[  ]Procedure(?:[  ]" + _NUM + r")?)(?![\w])"
)


def legal_spans(text: str) -> list[tuple[int, int]]:
    """Court names with their chamber, division or list in brackets, and rule citations: ``[(start, end)]``."""
    if not text:
        return []
    out = [(m.start(), m.end()) for m in _COURT_PART_RE.finditer(text)]
    out += [(m.start(), m.end()) for m in _RULE_CITE_RE.finditer(text)]
    out.sort()
    return out


# ---------------------------------------------------------------------------
# 3. Words of court and tribunal names
# ---------------------------------------------------------------------------

# HMCTS court and tribunal names (courts, tribunals, the chambers of the First-tier and Upper Tribunals, the
# divisions and lists of the High Court), the Scottish courts (Court of Session, High Court of Justiciary, Sheriff
# Court, Sheriff Appeal Court, Justice of the Peace Court), Northern Ireland and Ireland (Court of Judicature,
# District, Circuit, High, Court of Appeal, Supreme Court) and the US court structure (District, Circuit,
# Superior, Supreme, Probate, Surrogate's, Chancery, Common Pleas, Bankruptcy, Claims, Tax).
_COURT_WORDS = frozenset("""
court courts tribunal tribunals chamber chambers division divisions list lists bench
family chancery commercial admiralty property lands tax immigration asylum employment social entitlement
general regulatory administrative appeal appeals upper first-tier crown county magistrates magistrates' sheriff session
justiciary supreme superior district circuit probate surrogate surrogate's insolvency planning judicature
bankruptcy juvenile coroner's coroners and of the for
""".split())
_FUNCTION_WORDS = frozenset(("and", "of", "the", "for"))
_WORD_RE = re.compile(r"[^\W\d_][\w'’\-]*")


def court_words_only(surface: str) -> bool:
    """True when every word of ``surface`` is a public word of court and tribunal names ("Family", "Lands
    Chamber", "Chancery Division"). A surface with any other word is not."""
    words = [w.lower().replace("’", "'") for w in _WORD_RE.findall(surface)]
    if not words or len(words) > 5 or all(w in _FUNCTION_WORDS for w in words):
        return False
    return all(w in _COURT_WORDS for w in words)


# ---------------------------------------------------------------------------
# The two checks the masker calls (English only)
# ---------------------------------------------------------------------------

_NAME_KINDS = ("PERSON", "ORG")


def _overlaps(spans: Sequence[tuple[int, int]], s: int, e: int) -> bool:
    return any(a < e and s < b for a, b in spans)


def drop_model_find(text: str, s: int, e: int, kind: str, spans: Sequence[tuple[int, int]]) -> bool:
    """True when a model find of English text is law, not a name: a role label, a find over a court name with
    its chamber or a rule citation (``spans`` = ``legal_spans(text)``), or a name made only of court words."""
    if _overlaps(spans, s, e):
        return True
    if kind not in _NAME_KINDS:
        return False
    surface = text[s:e]
    if role_label(surface):
        return True
    # "the Respondents": the model span may leave "the" outside; the label alone is checked above
    return court_words_only(surface)


def model_entity_in_legal_text(text: str, s: int, e: int, kind: str, source: str, protected,
                               spans: Sequence[tuple[int, int]]) -> bool:
    """A dictionary match of a name that only the model found (``source`` "ner"): True when it falls inside a
    protected interval or a legal span of the text, or is itself a role label or a court word. ``protected`` is
    the masker's ``IntervalSet`` of the text."""
    if source != "ner" or kind not in _NAME_KINDS:
        return False
    if protected.overlaps(s, e) or _overlaps(spans, s, e):
        return True
    surface = text[s:e]
    return role_label(surface) or court_words_only(surface)


def model_source(d) -> str:
    """"ner" when the dictionary candidate ``d`` comes from a name that only the model found, else ""."""
    ent = getattr(d, "entity", None)
    if ent is not None:
        return "ner" if getattr(ent, "source", "") == "ner" else ""
    pend = getattr(d, "pending", None)
    if pend is not None and getattr(pend, "source", "") == "ner":
        return "ner"
    return ""


def cut_court_lines(text: str, s: int, e: int) -> tuple[int, int]:
    """A model name that runs over a line break and holds, on one side of the break, only court or department
    words ("Associate | Family" on one line, the firm's name on the next) loses that side: the words of a
    department line are not part of the name. Returns the new ``(start, end)``; ``start >= end`` when nothing
    is left."""
    while s < e:
        i = text.find("\n", s, e)
        if i < 0:
            break
        if court_words_only(text[s:i]):
            s = i + 1
            while s < e and text[s].isspace():
                s += 1
            continue
        j = text.rfind("\n", s, e)
        if court_words_only(text[j + 1:e]):
            e = j
            while e > s and text[e - 1].isspace():
                e -= 1
            continue
        break
    return s, e


# Post-nominal letters of the professional bodies, as they publish them (case counts): RICS (AssocRICS, MRICS,
# FRICS), Engineering Council (EngTech, IEng, CEng), IStructE, ICE, IMechE, IET, ICAEW and Chartered Accountants
# Ireland (ACA, FCA), ACCA, CIArb, CILEx, STEP (TEP), CIOB, RTPI, CIPD, the royal medical colleges, RIBA, King's or
# Queen's Counsel, US CPA, CFA, Esq., and the usual degrees. Short forms that are also surnames or words ("MA",
# "BA", "SC", "ATT") are left out.
_POST_NOMINALS = frozenset("""
AssocRICS MRICS FRICS EngTech IEng CEng MIStructE FIStructE MICE FICE MIMechE FIMechE MIET FIET ACA FCA ACCA FCCA
ACIArb MCIArb FCIArb CILEx FCILEx TEP MCIOB FCIOB MRTPI FRTPI MCIPD FCIPD MRCS FRCS MRCP FRCP MRCPsych FRCPsych
RIBA KC QC CPA CFA Esq ESQ LLM LLB PhD MBA MSc BSc
""".split())
_TAIL_TOKEN_RE = re.compile(r"[ ,]+([A-Za-z]{2,10})\.?[ ]*$")


def cut_post_nominals(text: str, s: int, e: int) -> tuple[int, int]:
    """A model name that ends with post-nominal letters ("... MRICS", "..., CEng MIStructE", "..., CPA") ends
    before them: the letters are a qualification, not part of the name. ``start >= end`` when nothing is left."""
    for _ in range(4):
        m = _TAIL_TOKEN_RE.search(text, s, e)
        if m is None or m.group(1) not in _POST_NOMINALS:
            break
        e = m.start()
        while e > s and text[e - 1] in " ,":
            e -= 1
    return s, e


def filter_model_cands(text: str, cands: Iterable, spans: Sequence[tuple[int, int]]) -> list:
    """The model candidates of English text without those ``drop_model_find`` refuses (a name over a line break
    first loses a side made only of court words, ``cut_court_lines``, and a name loses its post-nominal letters,
    ``cut_post_nominals``)."""
    out = []
    for c in cands:
        if c.kind in _NAME_KINDS:
            if "\n" in text[c.start:c.end]:
                c.start, c.end = cut_court_lines(text, c.start, c.end)
            c.start, c.end = cut_post_nominals(text, c.start, c.end)
            if c.end - c.start < 2:
                continue
        if not drop_model_find(text, c.start, c.end, c.kind, spans):
            out.append(c)
    return out
