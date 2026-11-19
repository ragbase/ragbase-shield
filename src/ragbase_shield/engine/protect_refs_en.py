"""English legal text that stays readable, round 2 of 0.4.5 (group "refs"). English texts only.

Called from ``locale.protected_intervals_en`` (one line), which runs only for a text read as English, so a French
output stays byte for byte the same. Every rule comes from a public format; examples are invented.

1. US county courts and captions. The grammar of US state trial courts ("Circuit Court of the Ninth Judicial
   Circuit in and for Orange County, Florida", "County Court in and for Pasco County", "District Court of Harris
   County, Texas"; state court system pages of Florida, Texas, California...) ends with "<Name> County" and often
   ", <State>". The caption of a pleading writes it in capitals ("HARRIS COUNTY, TEXAS", "SAN LUIS OBISPO COUNTY").
   Kept: the county name of one to four words with the word County or Parish, and the state after a comma when it
   is a state or a country name.
2. Rules of procedure and evidence by name and number: "Texas Rule of Civil Procedure 190.3", "Federal Rules of
   Evidence 803(6)", "Florida Rule of Judicial Administration 2.520", "California Rules of Court, rule 3.1110",
   and their Bluebook abbreviations (rule 12.9.3: "Fed. R. Civ. P. 26(b)(1)", "Tex. R. Civ. P. 194.2", "Fla. R.
   Civ. P. 1.442", "Fed. R. Evid. 408", "Fed. R. App. P. 4"). A rule number is public law, never a case number.
"""
from __future__ import annotations

import re

__all__ = ["legal_ref_spans_en"]

_W = r"[A-Z][\w'’\-]*"
_CW = r"[A-Z][A-Z'’\-]+"
_SP = r"[  ]"

# 1. "<Name> County, <State>" (mixed case, one to four name words) and "<NAME> COUNTY, <STATE>" (capitals).
_COUNTY_STATE_RE = re.compile(
    r"(?<![\w])(?:" + _W + _SP + r"){1,4}(?:County|Parish)(?:,?" + _SP + r"(?P<st>" + _W + r"(?:" + _SP + _W
    + r")?))?(?![\w])"
    r"|(?<![\w])(?:" + _CW + _SP + r"){1,4}(?:COUNTY|PARISH)(?:,?" + _SP + r"(?P<cst>" + _CW + r"(?:" + _SP + _CW
    + r")?))?(?![\w])"
)
_NAME_GOES_ON_RE = re.compile(_SP + r"(?:[A-Z]|&)")
# Words that open the phrase but are no part of the county name.
_LEAD_WORDS = frozenset({"in", "and", "for", "of", "the", "at", "from", "to", "residing", "venue", "court",
                         "county", "district", "circuit", "superior", "probate", "judicial", "state", "clerk",
                         "sheriff", "see", "within", "lies", "is", "proper"})

# 2. Rules by name and number.
_RULE_NAME_RE = re.compile(
    r"(?<![\w])(?:" + _W + _SP + r"){0,3}Rules?" + _SP + r"of" + _SP
    + r"(?:Civil|Criminal|Appellate|Bankruptcy|Family|Juvenile|Probate|Small[  ]Claims|Judicial|Professional|"
    r"Evidence|Court|Practice)"
    r"(?:" + _SP + r"(?:Procedure|Administration|Conduct|Responsibility))?"
    r"(?:,?" + _SP + r"(?:rule|Rule|r\.|§)?" + _SP + r"?\d{1,4}(?:\.\d{1,4}){0,2}(?:\([a-z0-9]{1,4}\)){0,4})?"
)
_RULE_ABBR_RE = re.compile(
    r"(?<![\w])(?:[A-Z][a-z]{1,5}\.(?:" + _SP + r"?[A-Z][a-z]{0,5}\.)?" + _SP + r"?)?R\." + _SP + r"?"
    r"(?:Civ\.|Crim\.|App\.|Evid\.|Bankr\.|Jud\.[  ]Admin\.|Prof\.[  ]Conduct)(?:" + _SP + r"?P\.)?"
    r"(?:" + _SP + r"?\d{1,4}(?:\.\d{1,4}){0,2}(?:\([a-z0-9]{1,4}\)){0,4})?"
)


def _county_spans(text: str, jurisdictions: frozenset) -> list[tuple[int, int]]:
    out: list[tuple[int, int]] = []
    for m in _COUNTY_STATE_RE.finditer(text):
        s, e = m.start(), m.end()
        st_group = "st" if m.group("st") is not None else "cst" if m.group("cst") is not None else None
        if st_group is None and _NAME_GOES_ON_RE.match(text, e):
            continue  # "Bayou Ridge County Mutual": a company named after a county, not the county
        if st_group is not None and m.group(st_group).lower() not in jurisdictions:
            e = m.start(st_group)  # ", Hollis": not a state, keep only the county
            while e > s and text[e - 1] in ",   ":
                e -= 1
        # drop the words before the county name that are not part of it ("in and for", "Court of")
        for w in re.finditer(r"[\w'’\-]+", text[s:e]):
            if w.group().lower() in _LEAD_WORDS and w.group().lower() not in ("county", "parish"):
                s = m.start() + w.end()
                continue
            break
        while s < e and not text[s].isalnum():
            s += 1
        name = text[s:e]
        if not re.match(r"[\w'’\-]+[  ]", name):
            continue  # no name word before "County"
        if name.split()[0].lower() in ("county", "parish"):
            continue
        out.append((s, e))
    return out


def legal_ref_spans_en(text: str, jurisdictions: frozenset) -> list[tuple[int, int]]:
    """The spans of rules 1 and 2 of this module."""
    out: list[tuple[int, int]] = []
    if "ounty" in text or "OUNTY" in text or "arish" in text or "ARISH" in text:
        out.extend(_county_spans(text, jurisdictions))
    if "Rule" in text:
        out.extend((m.start(), m.end()) for m in _RULE_NAME_RE.finditer(text))
    if "R." in text:
        out.extend((m.start(), m.end()) for m in _RULE_ABBR_RE.finditer(text))
    return out
