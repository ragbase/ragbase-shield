"""English identifiers announced by a label (v0.4.5, group "ids").

Registered from ``detectors.py`` (one line at its end), after ``detectors_ids``. Every function here carries
``langs = ("en",)``: it runs only on a text detected as English, so French output cannot move. Every rule reads a
label word of English documents or a published format; never a value or a name of a data set. Examples invented.

Sources of the formats:

- Company numbers: Companies House (8 characters: 8 digits, or a 2-letter register prefix such as SC, NI, OC, SO,
  NC, then 6 digits; "R" and 7 digits for old Northern Ireland companies). Irish CRO numbers: Companies
  Registration Office, up to 6 digits.
- VAT numbers: HMRC (GB + 9 digits, GB + 12 digits for a branch, GBGD / GBHA + 3 digits; XI for Northern Ireland);
  Irish Revenue (7 digits + 1 or 2 letters).
- Title numbers: HM Land Registry (a district prefix of 1 to 3 letters, then digits).
- Vehicles: DVLA registration marks (current "AB12 CDE", prefix "A123 BCD", suffix "ABC 123D", Northern Ireland
  "ABZ 1234"); Irish registrations ("241-D-12345"); ISO 3779 and 49 CFR 565 for the VIN (17 characters, check
  digit in position 9).
- Bank details: Pay.UK sort codes and Irish NSC (6 digits, "12-34-56"); UK and Irish account numbers (8 digits).
- Personal ids: HM Passport Office and US Department of State passports (9 digits, or letters + digits); DVLA
  driving licence (16 characters: 5 surname letters, 6 date digits, 2 initials, 1 digit, 2 check letters); US
  state licences by label; Irish PPS numbers (7 digits + 1 or 2 letters); IRS EIN ("12-3456789"); HMRC UTR
  (10 digits).
- Professional numbers: state bar numbers, the Illinois ARDC number, the SRA ID of the Solicitors Regulation
  Authority, New York notary registration numbers ("01AB1234567").
- Logins after a login label; the last four digits and the expiry date of a payment card after a card word.

Kinds: the existing families only. ID_CODE for company, title, vehicle, passport, licence, PPS, EIN, UTR and
professional numbers; VAT for VAT numbers; ACCOUNT_NUMBER for sort codes and account numbers; USERNAME for logins;
CARD for card fragments. A value is taken whole or not at all.
"""
from __future__ import annotations

import re
from functools import lru_cache
from typing import Iterator, Optional

from . import detectors as det
from .detectors import Candidate

__all__ = ["DETECTORS_EN_IDS", "find_en_labelled_ids", "find_en_shaped_ids", "vin_check_ok", "uk_licence_date_ok"]

# A labelled value ranks over a bare 9-digit SIREN or routing shape and over the bare-noun cue rules of
# ``detectors_ids`` (a label names the kind), under an e-mail or an IBAN.
_PRI = 9
_DET = "en_label_id"

_S = r"[  ]"  # one space inside a label

# ---------------------------------------------------------------------------
# Labels. One alternation, one named group per family; matched only where a stem occurs (``_scan_at_stems``).
# ---------------------------------------------------------------------------

_MARK = r"(?:number|no\.?|nos\.?|num\.?|nr\.?|#|id)"
_LABEL_RE = re.compile(
    r"(?i)(?<![\w/])(?:"
    # company numbers
    r"(?P<co>(?:company|companies" + _S + r"house)(?:" + _S + r"registration|" + _S + r"reg\.?)?" + _S + _MARK
    + r"|registered" + _S + r"(?:company" + _S + r")?(?:number|no\.?)"
    + r"|(?-i:LLP)" + _S + r"(?:registration" + _S + r")?(?:number|no\.?)"
    + r"|(?-i:CRN)"
    + r"|registered" + _S + r"in" + _S + r"(?:England(?:" + _S + r"(?:and|&)" + _S + r"Wales)?|Wales|Scotland|"
    r"Northern" + _S + r"Ireland|(?:the" + _S + r")?Republic" + _S + r"of" + _S + r"Ireland|Ireland))"
    r"|(?P<cro>(?-i:CRO)(?:" + _S + r"(?:registration" + _S + r")?(?:number|no\.?))?)"
    # VAT
    r"|(?P<vat>(?-i:VAT)(?:" + _S + r"(?:reg(?:istration)?\.?|registered))?(?:" + _S + r"(?:number|no\.?|#|id))?"
    r"|value" + _S + r"added" + _S + r"tax" + _S + r"(?:registration" + _S + r")?(?:number|no\.?))"
    # HM Land Registry
    r"|(?P<title>title" + _S + r"(?:number|no\.?|nos\.?)|land" + _S + r"registry" + _S + r"title)"
    r"|(?P<tbare>title)"
    # vehicles
    r"|(?P<veh>(?:vehicle" + _S + r")?registration(?:" + _S + r"(?:number|no\.?|mark|plate))?"
    r"|reg\.(?:" + _S + r"(?:no\.?|number|mark))?|reg" + _S + r"(?:no\.?|number|mark)|(?-i:VRM)"
    r"|(?:number|licen[cs]e)" + _S + r"plate)"
    r"|(?P<plate>plate(?:" + _S + r"(?:number|no\.?))?)"
    r"|(?P<vin>(?-i:VIN)|vehicle" + _S + r"identification" + _S + r"(?:number|no\.?)|chassis" + _S + r"(?:number|no\.?))"
    # bank details
    r"|(?P<sort>sort[  \-]?code|(?-i:NSC)|national" + _S + r"sort" + _S + r"code)"
    r"|(?P<acc>acc\.(?:" + _S + r"(?:no\.?|number))?|acc" + _S + r"(?:no\.?|number)|account" + _S + r"no\.?)"
    # personal ids
    r"|(?P<pass>passport(?:" + _S + r"(?:number|no\.?|#|num\.?))?)"
    r"|(?P<dl>driv(?:ing|er['’]?s?)" + _S + r"licen[cs]e(?:" + _S + r"(?:number|no\.?|#))?|(?-i:DL)" + _S + r"?(?:#|no\.?|number))"
    r"|(?P<pps>(?-i:PPSN?)(?:" + _S + r"(?:number|no\.?))?|personal" + _S + r"public" + _S + r"service" + _S + r"(?:number|no\.?))"
    r"|(?P<ein>(?-i:F?EIN)|employer" + _S + r"identification" + _S + r"(?:number|no\.?)"
    r"|(?:federal" + _S + r")?tax" + _S + r"(?:id|identification" + _S + r"(?:number|no\.?)))"
    r"|(?P<utr>(?-i:UTR)|unique" + _S + r"taxpayer" + _S + r"reference)"
    # professional numbers
    r"|(?P<bar>(?:state" + _S + r")?bar" + _S + r"(?:roll" + _S + r"|registration" + _S + r")?(?:number|no\.?|#|id)"
    r"|state" + _S + r"bar" + _S + r"of(?:" + _S + r"[A-Z][a-z]+){1,3}" + _S + r"(?:number|no\.?|#)"
    r"|(?-i:ARDC|SBN|BBO)(?:" + _S + r"(?:number|no\.?|#))?|attorney" + _S + r"registration" + _S + r"(?:number|no\.?))"
    r"|(?P<sra>(?-i:SRA)" + _S + r"(?:id|number|no\.?|#|registration" + _S + r"number))"
    r"|(?P<notary>(?:notary(?:" + _S + r"public)?|commission)" + _S + r"(?:registration" + _S + r")?(?:number|no\.?|#|id))"
    # logins
    r"|(?P<login>log[\-]?in|logon|user" + _S + r"?name|user" + _S + r"id)"
    r")(?![\w])"
)
_STEMS = ("compan", "registered", "llp", "crn", "cro", "vat", "value", "state", "title", "land", "regist", "reg", "vrm",
          "plate", "vin", "vehicle", "chassis", "sort", "nsc", "national", "acc", "passport", "driv", "dl", "pps",
          "personal", "ein", "employer", "tax", "utr", "unique", "bar", "ardc", "sbn", "bbo", "attorney", "sra",
          "notary", "commission", "log", "user")

# Gap words between a label and its value. "registered in England and Wales under company number" needs the
# company words; other labels take the short markers only.
_GAP_WORDS = frozenset({"no", "no.", "nos", "nos.", "nr", "nr.", "num", "num.", "number", "is", "was", "id"})
_GAP_WORDS_CO = _GAP_WORDS | {"under", "with", "as", "company", "registered", "registration", "reg", "reg.",
                              "companies", "house", "the"}
_GAP_TOKEN_RE = re.compile(r"[ \t ]*(?:(?P<p>[:#=(\[])|(?P<d>[\-–](?=[ \t ]))|(?P<w>[A-Za-z]+\.?))")

# ---------------------------------------------------------------------------
# Values (case-sensitive). Each ends at a token edge: no letter or digit after it, no "-12" or "/12" either.
# ---------------------------------------------------------------------------

_END = r"(?![A-Za-z0-9]|[\-/.][A-Za-z0-9])"
_V = {
    "co": r"(?:[A-Z]{2}" + _S + r"?\d{6}|R\d{7}|\d{6,8})",
    "cro": r"\d{4,6}",
    "vat": r"(?:GB" + _S + r"?(?:\d{3}" + _S + r"?\d{4}" + _S + r"?\d{2}(?:" + _S + r"?\d{3})?|(?:GD|HA)\d{3})"
           r"|XI" + _S + r"?\d{3}" + _S + r"?\d{4}" + _S + r"?\d{2}"
           r"|IE" + _S + r"?\d[0-9A-Z+*]\d{5}[A-W][A-IW]?"
           r"|\d{3}" + _S + r"?\d{4}" + _S + r"?\d{2})",
    "title": r"[A-Z]{0,3}\d{4,7}",
    "tbare": r"[A-Z]{1,3}\d{4,6}",
    "veh": r"(?:[A-Z]{2}\d{2}" + _S + r"?[A-Z]{3}|[A-Z]\d{1,3}" + _S + r"?[A-Z]{3}|[A-Z]{3}" + _S + r"?\d{1,3}[A-Z]"
           r"|[A-Z]{3}" + _S + r"?\d{1,4}|\d{2,3}[\-" + " " + r" ][A-Z]{1,2}[\-" + " " + r" ]\d{1,6})",
    "plate": r"(?=[A-Z0-9]{0,7}\d)(?=[A-Z0-9]{0,7}[A-Z])[A-Z0-9]{5,8}",  # US plates: 5 to 8 characters
    "vin": r"[A-Z0-9]{17}",
    "sort": r"\d{2}(?P<sep>[\-" + " " + r" ]?)\d{2}(?P=sep)\d{2}",
    "acc": r"\d{6,12}",
    "pass": r"[A-Z]{0,2}\d{6,9}",
    "dl": r"(?:[A-Z9]{5}\d{6}[A-Z9]{2}\d[A-Z]{2}|[A-Z]{0,2}\d[\d\-]{4,16}\d)",
    "pps": r"\d{7}[A-W][A-IW]?",
    "ein": r"\d{2}-\d{7}",
    "utr": r"\d{5}" + _S + r"?\d{5}",
    "bar": r"\d{4,8}",
    "sra": r"\d{5,7}",
    "notary": r"(?:\d{2}[A-Z]{2}\d{7}|[A-Z0-9]{0,4}\d{4,10})",
}
_V_RE = {k: re.compile(r"(?:" + v + r")" + _END) for k, v in _V.items()}
_V_RE["login"] = re.compile(r"[a-z0-9][a-z0-9._\-]{1,30}[a-z0-9](?![\w@])")

# English word endings: a letters-only login that ends like this is an ordinary word ("login required").
_WORD_ENDINGS = ("ed", "ing", "ly", "tion", "sion", "ment", "ness", "ful", "able", "ible", "ity", "ance", "ence")


@lru_cache(maxsize=1)
def _english_word():
    from . import locale as lc

    return lambda tok: lc.dictionary_word(tok, "en")


def _value_after(text: str, pos: int, group: str) -> Optional[tuple[int, int]]:
    """(start, end) of the value of ``group`` after a label ending at ``pos``: gap markers and words on the same
    line ("(no.", ":", "number is", "under company number"), then the value. A form label ending with ":" may
    have its value on the next line."""
    words = _GAP_WORDS_CO if group == "co" else _GAP_WORDS
    rx = _V_RE[group]
    n = len(text)
    p = pos
    colon = False
    for _ in range(6):
        q = p
        while q < n and text[q] in " \t ":
            q += 1
        if colon and q < n and text[q] == "\n":
            q += 1
            while q < n and text[q] in " \t ":
                q += 1
            colon = False
        m = rx.match(text, q)
        if m:
            return m.start(), m.end()
        g = _GAP_TOKEN_RE.match(text, p)
        if not g:
            return None
        if g.group("w") is not None and g.group("w").lower() not in words:
            return None
        colon = g.group("p") == ":"
        p = g.end()
    return None


_LOGIN_MARK_RE = re.compile(r"[:=]|\b(?:is|was)\b")
_YEAR_RE = re.compile(r"(?:19|20)\d{2}")


def _login_ok(value: str) -> bool:
    """A login value: holds a digit, ".", "_" or "-", or is one letters-only token that is not an English word."""
    if any(c.isdigit() or c in "._-" for c in value):
        return any(c.isalpha() for c in value)
    low = value.lower()
    return len(low) >= 5 and not _english_word()(low) and not low.endswith(_WORD_ENDINGS)


def _login_end_ok(text: str, e: int) -> bool:
    """A letters-only login ends its clause: a bracket, a sentence mark, a cell bar or the line end follows."""
    rest = text[e:e + 3]
    return rest == "" or rest[0] in ").,;:|\n\r" or rest.strip(" \t ") == ""


_CARD_WORD = r"(?:card|visa|mastercard|master" + _S + r"card|amex|american" + _S + r"express|discover|maestro)"
# "Visa ending 1234", "debit card ending in 1234", "Mastercard number ending 1234", "card, last four digits 1234":
# only card words between the brand and "ending" ("the credit period ending 2026" is not a card).
_CARD_LAST4_RE = re.compile(
    r"(?i)(?<![\w])" + _CARD_WORD + r"(?:[ \u00a0](?:debit|credit|card|number|no\.?))*,?[ \u00a0](?:ending(?:"
    + _S + r"in)?|last" + _S + r"(?:four|4)(?:" + _S + r"digits)?)[ \u00a0:]*(?P<v>\d{4})(?![\w/\-])"
)
_CARD_EXP_RE = re.compile(
    r"(?i)(?<![\w])(?:exp\.?|expiry|expires|expiration(?:" + _S + r"date)?|valid" + _S + r"thru|valid" + _S + r"until)"
    r"[  :]*(?P<v>(?:0[1-9]|1[0-2])/(?:\d{2}|20\d{2}))(?![\w/])"
)
_CARD_CTX_RE = re.compile(r"(?i)(?<![\w])" + _CARD_WORD + r"(?![\w])")  # a card word before an expiry date


def find_en_labelled_ids(text: str) -> Iterator[Candidate]:
    """Identifiers named by an English label (see the module docstring)."""
    has_digit = any(c.isdigit() for c in text)
    for lab in det._scan_at_stems(_LABEL_RE, text, _STEMS):
        group = lab.lastgroup
        if group is None or (group != "login" and not has_digit):
            continue
        got = _value_after(text, lab.end(), group)
        if got is None:
            continue
        s, e = got
        value = text[s:e]
        if group == "login":
            if not _login_ok(value):
                continue
            if value.isalpha():
                # "login is jdoe", "login: jdoe", "(login jdoe)": a marker or a bracket, and the value ends the clause
                marked = _LOGIN_MARK_RE.search(text, lab.end(), s) or text[lab.start() - 1:lab.start()] == "("
                if not marked or not _login_end_ok(text, e):
                    continue
            yield Candidate(s, e, "USERNAME", True, _PRI, _DET)
            continue
        if group in ("veh", "plate") and value.isdigit():
            continue
        if group == "vin" and sum(c.isdigit() for c in value) < 4:
            continue
        if det._is_amount(text, s, e) or _YEAR_RE.fullmatch(value):
            continue
        if group != "sort" and det._DATE_SHAPE_RE.fullmatch(value):
            continue  # "12-03-2019" is a date; a sort code ("12-34-56") is named by its own label
        kind = "VAT" if group == "vat" else "ACCOUNT_NUMBER" if group in ("sort", "acc") else "ID_CODE"
        yield Candidate(s, e, kind, True, _PRI, _DET)
    low = text.lower()
    if "ending" in low or "last" in low:
        for m in _CARD_LAST4_RE.finditer(text):
            yield Candidate(m.start("v"), m.end("v"), "CARD", True, _PRI, _DET)
    if "/" in text and ("exp" in low or "valid" in low):
        for m in _CARD_EXP_RE.finditer(text):
            ls = text.rfind("\n", 0, m.start()) + 1
            if _CARD_CTX_RE.search(text, max(ls, m.start() - 80), m.start()):
                yield Candidate(m.start("v"), m.end("v"), "CARD", True, _PRI, _DET)


# ---------------------------------------------------------------------------
# Formats strong enough without a label: a check digit or a date inside a fixed layout.
# ---------------------------------------------------------------------------

_VIN_RE = re.compile(r"(?<![A-Za-z0-9])[A-HJ-NPR-Z0-9]{17}(?![A-Za-z0-9])")
_VIN_VALUES = {**{str(d): d for d in range(10)},
               **dict(zip("ABCDEFGH", range(1, 9))), **dict(zip("JKLMN", range(1, 6))), "P": 7, "R": 9,
               **dict(zip("STUVWXYZ", range(2, 10)))}
_VIN_WEIGHTS = (8, 7, 6, 5, 4, 3, 2, 10, 0, 9, 8, 7, 6, 5, 4, 3, 2)


def vin_check_ok(vin: str) -> bool:
    """ISO 3779 / 49 CFR 565.15 check digit (position 9): sum of value x weight, mod 11, "X" for 10."""
    v = vin.upper()
    if len(v) != 17 or any(c not in _VIN_VALUES for c in v):
        return False
    r = sum(_VIN_VALUES[c] * w for c, w in zip(v, _VIN_WEIGHTS)) % 11
    return v[8] == ("X" if r == 10 else str(r))


_UK_DL_RE = re.compile(r"(?<![A-Za-z0-9])(?P<v>[A-Z][A-Z9]{4}(?P<d>\d{6})[A-Z][A-Z9]\d[A-Z]{2})(?![A-Za-z0-9])")


def uk_licence_date_ok(digits6: str) -> bool:
    """DVLA licence digits 6 to 11: decade digit, month (+50 for a woman), day, year digit."""
    month, day = int(digits6[1:3]), int(digits6[3:5])
    return (1 <= month <= 12 or 51 <= month <= 62) and 1 <= day <= 31


_NY_NOTARY_RE = re.compile(r"(?<![A-Za-z0-9])\d{2}[A-Z]{2}\d{7}(?![A-Za-z0-9])")


def find_en_shaped_ids(text: str) -> Iterator[Candidate]:
    """A VIN whose check digit passes (with letters and digits), a DVLA licence number whose date part is a real
    month and day, a New York notary registration number with "notary" in the 200 characters before it."""
    for m in _VIN_RE.finditer(text):
        v = m.group()
        if sum(c.isdigit() for c in v) >= 4 and sum(c.isalpha() for c in v) >= 3 and vin_check_ok(v):
            yield Candidate(m.start(), m.end(), "ID_CODE", True, _PRI, "vin")
    for m in _UK_DL_RE.finditer(text):
        if uk_licence_date_ok(m.group("d")):
            yield Candidate(m.start("v"), m.end("v"), "ID_CODE", True, _PRI, "uk_licence")
    if "notary" in text.lower():
        for m in _NY_NOTARY_RE.finditer(text):
            if "notary" in text[max(0, m.start() - 200):m.start()].lower():
                yield Candidate(m.start(), m.end(), "ID_CODE", True, _PRI, "notary_ny")


find_en_labelled_ids.langs = ("en",)  # type: ignore[attr-defined]
find_en_shaped_ids.langs = ("en",)  # type: ignore[attr-defined]

DETECTORS_EN_IDS = (find_en_labelled_ids, find_en_shaped_ids)
