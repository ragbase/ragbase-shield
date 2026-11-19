"""English legal text that stays readable, round 2 of 0.4.5 (group "refs"). English texts only.

Called from ``locale.protected_intervals_en`` and ``locale.law_name_intervals_en``, which run only for a text read
as English, so a French output stays byte for byte the same. Every rule comes from a public format; examples are
invented.

1. US counties and parishes. The grammar of US state trial courts ("Circuit Court of the Ninth Judicial Circuit in
   and for <Name> County, Florida", "District Court of <Name> County, Texas", "Superior Court of California, County
   of <Name>"; state court system pages) and pleading captions ("<NAME> COUNTY, <STATE>", "COUNTY OF <NAME>").
   The county name is short: one word, or two or three words when it opens with a place particle (San, Santa, St.,
   Fort, East...; the US Census county list) or when a court cue stands before it ("in and for", "of", "in").
   A person name never becomes part of a county: the name stops at a courtesy title, at a strong given name of the
   lexicon and at a word that the text writes after a courtesy title. In capitals the name starts only at the line
   start, a caption column, a comma, or after OF, FOR or IN (or "of", "for", "in": "filed in KENT COUNTY"). The state after a comma is kept when it is a
   jurisdiction.
2. Rules of procedure and evidence by name and number, with a jurisdiction or Federal, Model, Uniform or Local
   before them ("Ohio Rule of Civil Procedure 41", "Federal Rules of Evidence 702", "California Rules of Court,
   rule 8.204"), the court rules ("Illinois Supreme Court Rule 191", "Local Rule 7.1"), and the abbreviations of The
   Bluebook rule 12.9.3 and table T1 ("Fed. R. Civ. P. 12(b)(6)", "Ga. R. App. P. 9", "N.Y. C.P.L.R. 5501",
   "Pa. R.C.P. 1028", "Ohio Civ.R. 12(B)", "Ill. S. Ct. R. 191(a)") and of the Civil Procedure Rules of England and
   Wales ("CPR r 31.16", "CPR Part 24", "CPR PD 57AD", "FPR r 9.15"). A rule number is public law, never a case
   number.
"""
from __future__ import annotations

import re
from typing import Callable, Optional

__all__ = ["legal_ref_spans_en"]

_SP = r"[ \u00a0]"
_NAME_TOK_RE = re.compile(r"(?:St|Ste|Mt|Ft)\.|[A-Z][\w'’\-]*")
_CAPS_TOK_RE = re.compile(r"(?:ST|STE|MT|FT)\.|[A-Z][A-Z'’\-]+")
# Place particles that open a county name of two or three words (US Census county list: "San Luis Obispo", "St.
# Louis", "East Baton Rouge", "Fort Bend", "Los Angeles", "Prince George's", "Palm Beach").
_PARTICLES = frozenset({"san", "santa", "santo", "los", "las", "el", "la", "le", "de", "del", "du", "des", "st.",
                        "ste.", "saint", "sainte", "mt.", "mount", "ft.", "fort", "port", "new", "north", "south",
                        "east", "west", "upper", "lower", "lake", "grand", "prince", "princess", "queen", "king",
                        "palm", "van", "big", "little", "red", "glen", "indian", "contra"})
_TITLES = frozenset({"mr", "mrs", "ms", "mx", "miss", "dr", "mr.", "mrs.", "ms.", "mx.", "dr.", "sir", "dame",
                     "plaintiff", "defendant", "petitioner", "respondent", "claimant", "applicant", "debtor"})
# Words before a mixed-case county name that are a court cue: the name may then hold two or three words.
_CUE_WORDS = frozenset({"in", "for", "of", "the", "and"})
# Capitals: the words or marks after which a caption county name may start.
_CAPS_CUES = frozenset({"OF", "FOR", "IN"})
# Words after "County" that make "<Name> County <Word>" an office of the county, not a company named after it.
_OFFICE_WORDS = frozenset({
    "sheriff", "sheriff's", "clerk", "clerk's", "assessor", "assessor's", "recorder", "recorder's", "treasurer",
    "auditor", "attorney", "attorney's", "prosecutor", "prosecutor's", "court", "courts", "courthouse", "superior",
    "circuit", "district", "board", "commission", "commissioners", "department", "health", "hospital", "jail",
    "detention", "correctional", "water", "fire", "ems", "public", "school", "schools", "library", "planning",
    "building", "tax", "appraisal", "elections", "government", "council", "probate", "family", "juvenile",
    "justice", "municipal", "police", "housing", "parks", "transit", "airport", "emergency", "registrar",
    "coroner", "medical", "official", "records", "jury", "grand", "line", "road", "roads", "engineer",
})
# Words that end a county name after "County of" ("County of Kent Superior Court" keeps "County of Kent").
_STOP_AFTER = _OFFICE_WORDS | frozenset({"plaintiff", "defendant", "petitioner", "respondent", "and", "on", "at"})
_TITLE_NAME_RE = re.compile(r"(?<![\w])(?:Mr|Mrs|Ms|Mx|Miss|Dr)\.?[ \u00a0]+([A-Z][\w'’\-]+)(?:[ \u00a0]+([A-Z][\w'’\-]+))?")


class _Ctx:
    """What the county rules read from the whole text, built once and only when a county word is there."""

    def __init__(self, text: str, jurisdictions: frozenset, given: frozenset, fold: Callable[[str], str]):
        self.text = text
        self.jurisdictions = jurisdictions
        self.given = given
        self.fold = fold
        self._persons: Optional[frozenset] = None

    @property
    def persons(self) -> frozenset:
        """Words the text writes right after a courtesy title ("Mr Okafor", "Ms Delia Tully"): person words."""
        if self._persons is None:
            words = set()
            for m in _TITLE_NAME_RE.finditer(self.text):
                words.update(w.lower() for w in m.groups() if w)
            self._persons = frozenset(words)
        return self._persons

    def person_sign(self, word: str, after_particle: bool) -> bool:
        low = word.lower()
        if low in _TITLES:
            return True
        if low in self.persons:
            return True
        return not after_particle and self.fold(word) in self.given


def _tokens_before(text: str, end: int, tok_re: "re.Pattern[str]", limit: int) -> list[tuple[int, int, str]]:
    """Up to ``limit + 1`` name tokens that end right before ``end``, each separated by one space (nearest first)."""
    out: list[tuple[int, int, str]] = []
    pos = end
    for _ in range(limit + 1):
        if pos < 2 or text[pos - 1] not in " \u00a0":
            break
        j = pos - 1
        k = j
        while k > 0 and (text[k - 1].isalnum() or text[k - 1] in "'’-."):
            k -= 1
        m = tok_re.fullmatch(text, k, j)
        if m is None:
            # "St." with a dot, or a token that ends with a full stop of a sentence: retry without the dot
            m = tok_re.fullmatch(text, k, j - 1) if text[j - 1] == "." else None
            if m is None or text[k:j - 1].lower() + "." not in _PARTICLES:
                break
        out.append((k, j, text[k:j]))
        pos = k
    return out


def _word_before(text: str, s: int) -> str:
    """The word or mark right before ``s`` ("" at the line start)."""
    i = s
    while i > 0 and text[i - 1] in " \u00a0\t":
        i -= 1
    if i == 0 or text[i - 1] in "\r\n":
        return ""
    if not text[i - 1].isalnum():
        return text[i - 1]
    k = i
    while k > 0 and text[k - 1].isalnum():
        k -= 1
    return text[k:i]


_STATE_RE = re.compile(r",?" + _SP + r"([A-Z][\w'’\-]*(?:" + _SP + r"[A-Z][\w'’\-]*){0,2})")


def _state_end(c: _Ctx, e: int, caps: bool) -> int:
    """The end of ", <State>" after a county at ``e`` when the state is a jurisdiction, else ``e``."""
    text = c.text
    m = _STATE_RE.match(text, e)
    if m is None:
        return e
    words = m.group(1).split()
    for n in range(len(words), 0, -1):
        cand = " ".join(words[:n])
        if cand.lower() in c.jurisdictions:
            if caps and not cand.isupper():
                continue
            return m.start(1) + len(cand)
    return e


def _mixed_county(c: _Ctx, s_kw: int, e_kw: int) -> Optional[tuple[int, int]]:
    text = c.text
    toks = _tokens_before(text, s_kw, _NAME_TOK_RE, 3)
    if not toks or toks[0][2].lower() in ("county", "parish"):
        return None
    run = toks[:3]
    full_run = len(toks) <= 3  # no fourth capital word before: the run starts after a cue, a mark or a line start
    words = [t[2] for t in reversed(run)]  # left to right
    take = 1
    if len(words) >= 2 and full_run:
        first = words[0].lower()
        cue = _word_before(text, run[-1][0])
        if first in _PARTICLES or (len(words) == 2 and (cue.lower() in _CUE_WORDS or cue in (",", "", "("))):
            take = len(words)
    if take == 1 and len(words) >= 2 and words[-2].lower() in _PARTICLES:
        take = 2  # "with St. Louis County": the particle and the word after it
    chosen = words[-take:]
    # a person sign on a word before the nearest one: the run is a person name and the county, keep the nearest
    if len(chosen) > 1 and any(c.person_sign(w, j > 0 and chosen[j - 1].lower() in _PARTICLES)
                               for j, w in enumerate(chosen[:-1])):
        chosen = chosen[-1:]
    if chosen[-1].lower() in _TITLES:
        return None
    if not chosen:
        return None
    start = run[len(chosen) - 1][0]
    e = e_kw
    st = _state_end(c, e, caps=False)
    if st == e:
        nxt = re.compile(_SP + r"([A-Z][\w'’\-]*)").match(text, e)
        if nxt is not None and nxt.group(1).lower() not in _OFFICE_WORDS:
            return None  # "Bayou Ridge County Mutual": a company named after a county, not the county
    return start, st


def _caps_county(c: _Ctx, s_kw: int, e_kw: int) -> Optional[tuple[int, int]]:
    text = c.text
    toks = _tokens_before(text, s_kw, _CAPS_TOK_RE, 3)
    if not toks:
        return None
    best = None
    for n in range(1, min(3, len(toks)) + 1):
        run = toks[:n]
        words = [t[2] for t in reversed(run)]
        # caption capitals: a title, a role word or a person of the text stops the name; three words only after a
        # place particle ("SAN LUIS OBISPO"). The cue rule below keeps a person name out ("PLAINTIFF JANE ROE
        # KENT COUNTY" has no cue before the county name).
        bad = any(c.person_sign(w, True) for w in words[:-1])
        if bad or words[-1].lower() in _TITLES or (n == 3 and words[0].lower() not in _PARTICLES):
            break
        s = run[-1][0]
        cue = _word_before(text, s)
        column = s >= 2 and text[s - 2:s] in ("  ", "\t ", " \t") or s >= 1 and text[s - 1] == "\t"
        if cue == "" or cue in _CAPS_CUES or cue in ("of", "for", "in") or cue in (",", "§", ")", "(", ":") or column:
            best = s
    if best is None:
        return None
    return best, _state_end(c, e_kw, caps=True)


_COUNTY_KW_RE = re.compile(r"(?<![\w])(?:County|Parish|COUNTY|PARISH)(?![\w])")
_COUNTY_OF_RE = re.compile(r"(?<![\w])(?:(?P<m>County|Parish)|(?P<c>COUNTY|PARISH))" + _SP + r"(?:of|OF)" + _SP
                           + r"(?:(?:the|THE)" + _SP + r")?")


def _county_of(c: _Ctx, m: "re.Match[str]") -> Optional[tuple[int, int]]:
    """ "County of Santa Clara", "Parish of St. Tammany", "COUNTY OF SAN MATEO": one to three name words."""
    text = c.text
    caps = m.group("c") is not None
    tok_re = _CAPS_TOK_RE if caps else _NAME_TOK_RE
    pos = m.end()
    words: list[str] = []
    end = None
    for _ in range(3):
        t = tok_re.match(text, pos)
        if t is None:
            break
        w = t.group()
        low = w.lower()
        if low in _STOP_AFTER or (w.endswith(".") and low not in _PARTICLES):
            break
        if not words and low in _TITLES:
            return None
        if words:
            # a second or third word only after a place particle ("County of Santa Clara", "Parish of St. Tammany")
            if words[0].lower() not in _PARTICLES or c.person_sign(w, words[-1].lower() in _PARTICLES):
                break
        words.append(w)
        end = t.end()
        if text[end:end + 1] in ("\u0020", "\u00a0"):
            pos = end + 1
            continue
        break
    if end is None or words[-1].lower() in _PARTICLES:
        return None  # no name, or a particle alone
    return m.start(), _state_end(c, end, caps)


# ---------------------------------------------------------------------------
# 2. Rules of procedure and evidence
# ---------------------------------------------------------------------------

_RULE_NAME_RE = re.compile(
    r"(?<![\w])Rules?" + _SP + r"of" + _SP
    + r"(?:Civil|Criminal|Appellate|Bankruptcy|Family|Juvenile|Probate|Small[ \u00a0]Claims|Judicial|Professional|"
    r"Evidence|Court|Practice)"
    r"(?:" + _SP + r"(?:Procedure|Administration|Conduct|Responsibility))?"
    r"(?:,?" + _SP + r"(?:rule|Rule|r\.|§)?" + _SP + r"?\d{1,4}(?:\.\d{1,4}){0,2}(?:\([A-Za-z0-9]{1,4}\)){0,4})?"
)
_COURT_RULE_RE = re.compile(
    r"(?<![\w])(?:(?:Supreme|Superior)" + _SP + r"Court|Local(?:" + _SP + r"(?:Civil|Criminal|Bankruptcy))?)"
    + _SP + r"Rules?" + _SP + r"\d{1,4}(?:\.\d{1,4}){0,2}(?:\([A-Za-z0-9]{1,4}\)){0,4}"
)
_PREFIX_WORDS = frozenset({"federal", "model", "uniform", "local", "aba"})
_NUM = r"(?:" + _SP + r"?(?:§" + _SP + r"?)?\d{1,4}(?:\.\d{1,4}){0,2}(?:\([A-Za-z0-9]{1,4}\)){0,4})?"
# The Bluebook table T1 abbreviation of a state before a rule ("Fla.", "N.Y.", "Ohio", "Pa.").
_ST_ABBR = r"(?:(?:[A-Z][a-z]{1,4}\.|[A-Z]\.[A-Z]\.|Ohio|Iowa|Utah|Idaho|Maine|Guam)" + _SP + r"?)"
_RULE_ABBR_RE = re.compile(
    r"(?<![\w])(?:"
    r"(?:[A-Z][a-z]{1,5}\.(?:" + _SP + r"?[A-Z][a-z]{0,5}\.)?" + _SP + r"?)?R\." + _SP + r"?"
    r"(?:Civ\.|Crim\.|App\.|Evid\.|Bankr\.|Jud\.[ \u00a0]Admin\.|Prof\.[ \u00a0]Conduct)(?:" + _SP + r"?P\.)?" + _NUM
    + r"|" + _ST_ABBR + r"?C\.P\.L\.R\.(?:" + _SP + r"?§)?" + _NUM
    + r"|" + _ST_ABBR + r"R\.C\.P\.(?:" + _SP + r"No\.)?" + _NUM
    + r"|" + _ST_ABBR + r"Civ\.?" + _SP + r"?R\." + _NUM
    + r"|" + _ST_ABBR + r"?S\." + _SP + r"?Ct\." + _SP + r"?R\." + _NUM
    + r"|(?<![A-Za-z])CPLR" + _SP + r"(?:§" + _SP + r"?)?\d{1,4}(?:\([A-Za-z0-9]{1,4}\)){0,4}"
    # Civil Procedure Rules 1998, Criminal Procedure Rules, Family Procedure Rules 2010 (England and Wales)
    + r"|(?<![A-Za-z])(?:CPR|CrimPR|FPR)" + _SP + r"(?:(?:r\.?|rr\.?|rule|Part|PD)" + _SP + r"?\d{1,3}[A-Z]{0,2}"
    r"(?:\.\d{1,3}[A-Z]?){0,2}|\d{1,3}\.\d{1,3}[A-Z]?(?:\.\d{1,3})?)(?:\(\d{1,2}\)(?:\([a-z]\))?)?"
    r")"
)
_PREFIX_TOK_RE = re.compile(r"[A-Z][\w'’.\-]*")


def _rule_prefix(text: str, s: int, jurisdictions: frozenset) -> int:
    """Start of the accepted prefix before "Rule(s) of" or "Supreme Court Rule": a jurisdiction ("Texas", "New
    York"), Federal, Model, Uniform, Local or "ABA Model". A person name before the rule is never part of it."""
    toks = []
    pos = s
    for _ in range(3):
        if pos < 2 or text[pos - 1] not in " \u00a0":
            break
        k = pos - 1
        while k > 0 and (text[k - 1].isalnum() or text[k - 1] in "'’.-"):
            k -= 1
        if not _PREFIX_TOK_RE.fullmatch(text, k, pos - 1):
            break
        toks.append((k, text[k:pos - 1]))
        pos = k
    best = s
    for n in range(1, len(toks) + 1):
        words = [w for _, w in reversed(toks[:n])]
        phrase = " ".join(words).lower()
        if phrase in jurisdictions or phrase in _PREFIX_WORDS or phrase == "aba model":
            best = toks[n - 1][0]
    return best


def legal_ref_spans_en(text: str, jurisdictions: frozenset, given: frozenset = frozenset(),
                       fold: Callable[[str], str] = str.lower) -> list[tuple[int, int]]:
    """The spans of rules 1 and 2 of this module. ``given``: strong given names of the lexicon (folded with
    ``fold``)."""
    out: list[tuple[int, int]] = []
    if "ounty" in text or "OUNTY" in text or "arish" in text or "ARISH" in text:
        c = _Ctx(text, jurisdictions, given, fold)
        for m in _COUNTY_KW_RE.finditer(text):
            sp = _caps_county(c, m.start(), m.end()) if m.group().isupper() else _mixed_county(c, m.start(), m.end())
            if sp is not None:
                out.append(sp)
        for m in _COUNTY_OF_RE.finditer(text):
            sp = _county_of(c, m)
            if sp is not None:
                out.append(sp)
    if "Rule" in text:
        for m in _RULE_NAME_RE.finditer(text):
            out.append((_rule_prefix(text, m.start(), jurisdictions), m.end()))
        for m in _COURT_RULE_RE.finditer(text):
            out.append((_rule_prefix(text, m.start(), jurisdictions), m.end()))
    if "R." in text or "CPR" in text or "FPR" in text or "CPLR" in text:
        out.extend((m.start(), m.end()) for m in _RULE_ABBR_RE.finditer(text))
    return out
