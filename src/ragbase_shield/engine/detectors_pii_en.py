"""Identifiers, post codes and address lines of short English texts (0.4.5 round 3, lane "pii").

Registered from ``detectors.py`` (one line at its end, added to ``DETECTORS_EN``). Every function carries
``langs = ("en",)`` and ``canary = False``: a text read as French never runs it, and the last canary of any text stays
as before, so the French output cannot move. The rules read the shapes and the label words of everyday English
texts (forms, e-mails, messages, notices); they hold no value and no name of any data set. Examples are invented.

1. ``find_digit_chains``: a number of 9 to 20 digits, written in one piece or in groups ("+91 98765 43210",
   "(555) 0123456", "123.456.7890", "12345 67890", "4000000000000002") is an identifier: a phone, an account, a
   card, a tax or social number. Refused: an amount (currency mark before, "%" or a money word after, a decimal
   tail ".25"), a list of years, groups of one digit joined by spaces. The kind follows the label word before it
   (phone or card words); else ID_CODE, which the masker drops inside protected legal text.
2. ``find_code_tokens``: a code of capitals and digits in one token ("AB12345CD", "XK7714302", "Q4410837A") or in
   groups with one separator ("SMITH.701015.J9.9AB", "QW 123456 A9 999"): an id card, a passport, a licence. Refused:
   a number with a unit ("250MG", "1080P"), a word with a version or a year ("WINDOWS10"), technical names
   ("SHA256", "COVID19"), a CELEX number of EU law, a hex colour after "#".
3. ``find_cued_values``: the value after a label word of a document or a card ("passport", "driver's license",
   "ID card", "national ID", "tax ID", "social security number", "card ending in", "phone", "zip code",
   "postal code"), also when its shape alone is too short or too plain for rules 1 and 2 ("ending in 4417",
   "Tax ID: 51207", "call 555-0147", "postal code: 99999").
4. ``find_postcodes``: a full UK postcode ("ZZ9 9ZZ", Royal Mail format) or a full Canadian postal code ("K9Z 9Z9",
   Canada Post format) alone; a US ZIP+4 ("99999-1234").
5. ``find_address_lines``: a street line of a letter or a form: a house number and a street name ending in a street
   word ("4821 Quillfern Road"), the street then "#742" or "No. 58", a numbered rural road after an address word
   ("at Range Road 274"), with the unit, the town and the post code that follow on the same line; the value of an
   "Address:", "Street:" or "Building No.:" field.
"""
from __future__ import annotations

import re
from functools import lru_cache
from typing import Iterator

from . import detectors as det
from .detectors import Candidate

__all__ = ["DETECTORS_PII_EN", "find_digit_chains", "find_code_tokens", "find_cued_values", "find_postcodes",
           "find_address_lines"]

# A find of this module ranks under every other detector of the same span: the specific detectors keep their kind
# and their code when they read the same characters.
_PRI = 2
_SP = "[  ]"

# ---------------------------------------------------------------------------
# Shared word tests
# ---------------------------------------------------------------------------

_CURRENCY_BEFORE_RE = re.compile(
    r"(?:[$£€¥₹₩₽¢]|\b(?:Rs|INR|USD|EUR|GBP|CAD|AUD|NZD|CHF|JPY|CNY|SGD|HKD|ZAR|AED|SAR|dollars?|pounds?|euros?)"
    r")[  ]?\.?[  ]?\Z", re.IGNORECASE)
_AMOUNT_AFTER_RE = re.compile(
    r"[  ]?(?:%|percent\b|per[  ]cent\b|dollars?\b|pounds?\b|euros?\b|rupees?\b|cents?\b|pence\b|"
    r"USD\b|EUR\b|GBP\b|CAD\b|AUD\b|INR\b|shares?\b|units?\b|tonnes?\b|tons?\b|kg\b|km\b|mg\b|ml\b|mL\b|"
    r"grams?\b|litres?\b|liters?\b|miles?\b|metres?\b|meters?\b|people\b|users?\b|views?\b|downloads?\b|"
    r"visitors?\b|times\b|years?\b|bytes?\b)")
_PHONE_CUE_RE = re.compile(
    r"(?i)(?:\b(?:phone|telephone|tel|mobile|cell|cellphone|fax|whats ?app|hotline|helpline|call|calling|called|"
    r"dial|ring|sms|contact number|contact no|reach(?:ed)?(?: (?:me|us|him|her|them))? (?:at|on))\b\.?|\bph\b\.?)"
    r"[^\n.;]{0,24}\Z")
_CARD_CUE_RE = re.compile(
    r"(?i)\b(?:card|visa|master ?card|amex|american express|discover|maestro|debit|credit|ending (?:in|with)|"
    r"ends (?:in|with))\b[^\n.;]{0,24}\Z")


def _kind_by_cue(text: str, start: int) -> str:
    lo = max(0, start - 40)
    if _PHONE_CUE_RE.search(text, lo, start):
        return "PHONE"
    if _CARD_CUE_RE.search(text, lo, start):
        return "CARD"
    return "ID_CODE"


def _amount_at(text: str, s: int, e: int) -> bool:
    if _CURRENCY_BEFORE_RE.search(text, max(0, s - 12), s):
        return True
    return _AMOUNT_AFTER_RE.match(text, e) is not None


@lru_cache(maxsize=1)
def _english_words() -> frozenset:
    """Folded English words that are no name: the vocabulary, stop words and legal terms of the English bundle."""
    from .locale import bundle

    b = bundle("en")
    return frozenset(b.vocab | b.stopwords | b.legal_terms | b.months_days)


def _dictionary_word(low: str) -> bool:
    if low in _english_words():
        return True
    try:
        from .en_cross_guard import dictionary_word
    except ImportError:  # pragma: no cover
        return False
    return dictionary_word(low)


# ---------------------------------------------------------------------------
# 1. Digit chains
# ---------------------------------------------------------------------------

_SEP = "(?:[  ]?[.\\-\u2011–][  ]?|[  ])"
_CHAIN_RE = re.compile(
    r"(?<![\w%/@.,+:\-])"
    r"(?:\+" + _SP + r"?)?"
    r"(?:\(\d{1,5}\)" + _SEP + r"?|\d{1,20})"
    r"(?:(?:" + _SEP + r"|" + _SEP + r"?\(\d{1,5}\)" + _SEP + r"?)\d{1,8}){0,7}"
    r"(?![\w@]|[.,:/\-]?\d)"
)
_GROUP_RE = re.compile(r"\d+")
_YEAR_RE = re.compile(r"(?:19|20)\d{2}")
# a letter prefix glued by a hyphen ("ID-482211093") lets the chain start after the hyphen
_PREFIX_HYPHEN_RE = re.compile(r"[A-Za-z]{1,6}-\Z")


def _chain_ok(text: str, m: "re.Match[str]") -> bool:
    v = m.group()
    groups = _GROUP_RE.findall(v)
    digits = sum(len(g) for g in groups)
    if not 9 <= digits <= 20:
        return False
    body = v.lstrip("+  ")
    seps = re.findall(r"[^\d()]+", body)
    spaced = any(sp.strip("  ") == "" for sp in seps)
    if spaced:
        lead = 1 if v.startswith("+") else 0
        if len(groups) > 6 or any(len(g) < 2 for g in groups[lead:]):
            return False
    if len(groups) >= 2 and all(len(g) == 4 and _YEAR_RE.fullmatch(g) for g in groups):
        return False  # "1990 2000 2010", "2010 - 2015 - 2020": years
    if len(groups) == 2 and len(seps) == 1 and seps[0] in (".", ",") and len(groups[1]) <= 2:
        return False  # "1234567.50": an amount
    if digits <= 11 and _amount_at(text, m.start(), m.end()):
        return False  # no amount of money is written with 12 digits or more and no thousands mark
    return True


def find_digit_chains(text: str) -> Iterator[Candidate]:
    """Rule 1: numbers of 9 to 20 digits (see the module notes)."""
    runs = det._digit_run_starts(text)
    if runs is not None and len(runs) == 0:
        return
    starts: set[int] = set()
    if runs is None:
        cands = _CHAIN_RE.finditer(text)
    else:
        for p in runs:
            starts.add(p)
            if p >= 1 and text[p - 1] in "(":
                starts.add(p - 1)
            if p >= 1 and text[p - 1] == "+":
                starts.add(p - 1)
            if p >= 2 and text[p - 2] == "+" and text[p - 1] in "  ":
                starts.add(p - 2)
        cands = []
        last = -1
        for p in sorted(starts):
            if p < last:
                continue
            mm = _CHAIN_RE.match(text, p)
            if mm is not None:
                cands.append(mm)
                last = mm.end()
    for m in cands:
        s = m.start()
        if s > 0 and text[s - 1] == "-" and not _PREFIX_HYPHEN_RE.search(text, max(0, s - 7), s):
            continue
        if not _chain_ok(text, m):
            continue
        v = m.group()
        if re.fullmatch(r"\d{5}-\d{4}", v):
            yield Candidate(s, m.end(), "ADDRESS", True, _PRI, "pii_zip4")  # a US ZIP+4
            continue
        yield Candidate(s, m.end(), _kind_by_cue(text, s), True, _PRI, "pii_digits")


# ---------------------------------------------------------------------------
# 2. Codes of capitals and digits
# ---------------------------------------------------------------------------

_CODE_RE = re.compile(r"(?<![\w\-./@#&])(?=[A-Z]*\d)(?=\d*[A-Z])[A-Z0-9]{6,24}(?![\w@]|[\-./][A-Za-z0-9])")
_HASH_CODE_RE = re.compile(r"(?<=#)(?=[A-Z]*\d)(?=\d*[A-Z])[A-Z0-9]{6,24}(?![\w@]|[\-./][A-Za-z0-9])")
_UNIT_RE = re.compile(
    r"\d+(?:KM|KG|MG|ML|GB|MB|TB|KB|MHZ|GHZ|KHZ|HZ|KW|KWH|MW|MWH|GW|PX|DPI|FPS|MM|CM|HP|CC|MAH|LBS|OZ|PM|AM|"
    r"TH|ST|ND|RD|K|M|B|X|P|D|V|W|A|S|H|G|L)")
_TECH_CODES = frozenset({
    "COVID19", "SARSCOV2", "SHA256", "SHA512", "SHA384", "SHA224", "AES128", "AES256", "RSA2048", "RSA4096",
    "OAUTH2", "IPV4", "IPV6", "UTF8", "UTF16", "UTF32", "HTTP2", "HTTP3", "H264", "H265", "X86", "X8664", "ARM64",
    "WIN32", "WIN64", "MPEG4", "PDFA1", "ISO8601", "ISO9001", "ISO27001", "ISO14001", "IEC62304", "PCIDSS",
    "BASE64", "WEB20", "WEB30", "GPT4", "GPT35", "MP3", "MP4", "1080P", "2160P", "720P", "4K", "8K",
})
_CELEX_RE = re.compile(r"[1-9]\d{4}[A-Z]{1,2}\d{4}")
_WORD_NUM_RE = re.compile(r"([A-Z]{3,})(\d{1,4})")
# a bank's BIC (ISO 9362: bank, country, location, optional branch) names an institution, not a person
_BIC_RE = re.compile(r"[A-Z]{6}[A-Z0-9]{2}(?:[A-Z0-9]{3})?")
# the short code of a public form or a model ("IHT400", "SH01", "ET1", "XPS13"): two to four capitals and two or
# three digits
_FORM_CODE_RE = re.compile(r"[A-Z]{2,4}\d{2,3}")
_FORM_BEFORE_RE = re.compile(r"(?i)\b(?:forms?|schedule|model|version|type|series|flight|route|bus|room)[ \u00a0]*\Z")


def _code_ok(v: str, text: str = "", start: int = 0) -> bool:
    digits = sum(ch.isdigit() for ch in v)
    if digits < 2 and not (digits >= 1 and len(v) >= 8):
        return False
    if v in _TECH_CODES or _UNIT_RE.fullmatch(v) or _CELEX_RE.fullmatch(v) or _FORM_CODE_RE.fullmatch(v):
        return False
    if _BIC_RE.fullmatch(v) and digits <= 2:
        return False
    if text and _FORM_BEFORE_RE.search(text, max(0, start - 12), start):
        return False
    m = _WORD_NUM_RE.fullmatch(v)
    if m and _dictionary_word(m.group(1).lower()):
        return False  # "WINDOWS10", "AGENDA2030": a word with a number
    m = re.fullmatch(r"(\d{1,4})([A-Z]{3,})", v)
    if m and _dictionary_word(m.group(2).lower()):
        return False  # "24HOURS", "3DAYS"
    return True


_CHAIN_CODE_RE = re.compile(
    r"(?<![\w\-./@#])(?:[A-ZÀ-Þ]{5}|[A-Z0-9]{0,7}\d[A-Z0-9]{0,7})(?P<sep>[ .\- ]|[  ][\-–][  ])[A-Z0-9]{1,8}(?:(?P=sep)[A-Z0-9]{1,8}){1,4}"
    r"(?![\w@]|[\-.][A-Za-z0-9])")


def _chain_code_ok(v: str, sep: str) -> bool:
    parts = v.split(sep)
    digits = sum(ch.isdigit() for ch in v)
    letters = sum(ch.isalpha() for ch in v)
    if digits < 6 or letters < 2:
        return False
    mixed = any(any(c.isdigit() for c in p) and any(c.isalpha() for c in p) for p in parts)
    lead = parts[0].isalpha() and 4 <= len(parts[0]) <= 6 and parts[1].isdigit() and len(parts[1]) >= 5
    if not (mixed or lead):
        return False
    if sep.strip() == "":
        for p in parts:
            if p.isalpha() and len(p) >= 2 and _dictionary_word(p.lower()) and p not in parts[:1]:
                return False  # a word of the sentence written in capitals
    return True


def find_code_tokens(text: str) -> Iterator[Candidate]:
    """Rule 2: codes of capitals and digits (see the module notes)."""
    if not any(c.isdigit() for c in text):
        return
    for m in _CODE_RE.finditer(text):
        if _code_ok(m.group(), text, m.start()):
            yield Candidate(m.start(), m.end(), "ID_CODE", True, _PRI, "pii_code")
    for m in _HASH_CODE_RE.finditer(text):
        v = m.group()
        if (len(v) in (6, 8) and re.fullmatch(r"[0-9A-F]+", v)) or not _code_ok(v, text, m.start()):
            continue  # "#FF5733": a colour
        yield Candidate(m.start(), m.end(), "ID_CODE", True, _PRI, "pii_code")
    for m in _CHAIN_CODE_RE.finditer(text):
        if _chain_code_ok(m.group(), m.group("sep")):
            yield Candidate(m.start(), m.end(), "ID_CODE", True, _PRI, "pii_code_chain")


# ---------------------------------------------------------------------------
# 3. Values after a label word
# ---------------------------------------------------------------------------

_CUE_RE = re.compile(
    r"(?i)(?<![\w])(?:"
    r"(?P<doc>passports?|driv(?:er|ing|ers|er['’]s)[  \-]?licen[cs]es?|licen[cs]e|(?-i:DL)|"
    r"(?:national|citizen|voter|resident|residence|government|state|personal|student|employee|staff|member|"
    r"patient|military)[  \-](?:issued[  \-])?(?:id|identity|identification)(?:[  \-]card)?|"
    r"id(?:entity)?[  \-]card|identification(?:[  \-](?:number|no\.?|card|code))?|(?-i:ID)|"
    r"(?-i:Id)|aadhaa?r|(?-i:PAN)(?:[  \-]card)?|(?-i:NRIC|CNIC|NIC|DNI|NIE|CURP|RFC)|"
    r"tax(?:payer)?[  \-]?(?:id(?:entification)?|identifier|number|no\.?|reference|ref\.?|code|file|"
    r"registration)|(?-i:TIN|TFN|EIN|UTR|NIF|GSTIN|ITIN)|"
    r"social[  \-](?:security|insurance)|(?-i:SSN|SIN|NIN|NINO)|national[  \-]insurance|"
    r"medicare|health[  \-](?:card|insurance|number))"
    r"|(?P<card>(?:credit|debit|bank|payment|visa|master[  \-]?card|amex)[  \-]?card|card|"
    r"ending[  \-](?:in|with)|ends[  \-](?:in|with))"
    r"|(?P<phone>phone|telephone|tel\.?|mobile|cell(?:phone)?|fax|whats[  \-]?app|hotline|helpline|"
    r"contact[  \-](?:number|no\.?)|call(?:ing)?|reach(?:ed)?(?:[  \-](?:me|us|him|her|them))?"
    r"[  \-](?:at|on))"
    r"|(?P<zip>zip(?:[  \-]?code)?|postal[  \-]code|post[  \-]?code|pin[  \-]?code|"
    r"(?-i:PIN))"
    r")(?![\w])")
_GAP_RE = re.compile(
    r"(?i)(?:[ \t ]*(?:[:#=(\-–—]|\b(?:numbers?|nos?\.?|num\.?|is|was|of|reads?|reading|ending|in|with|on|"
    r"file|as|at|provided|given|below|card|details?|records?|reference|ref\.?|area|region)\b)){0,4}[ \t ]*")
_ID_VALUE_RE = re.compile(r"\+?[A-Z0-9](?:[A-Z0-9]|[ .\-/ ](?=[A-Z0-9])){2,30}")
_PHONE_VALUE_RE = re.compile(
    r"\+?[  ]?(?:\(\d{1,5}\)[ .\- ]?)?\d(?:\d|[ .\- ](?=\d)|[  ]?\(\d{1,5}\)[  ]?){5,22}"
    r"(?![\w])")
_ZIP_VALUE_RE = re.compile(
    r"(?:\d{5}(?:[ \-]\d{4})?|\d{6}|\d{3}[  ]\d{3}|\d{4}(?:[  ]?[A-Z]{2})?|"
    r"[A-Z]{1,2}\d[A-Z\d]?(?:[  ]?\d[A-Z]{2})?|[A-Z]\d[A-Z](?:[ \- ]?\d[A-Z]\d)?)(?![\w\-])")


def _trim_value(v: str) -> str:
    """Drop the trailing groups that are plain capital words ("123-45-6789 DOB" keeps the number)."""
    parts = re.split(r"([  ]+)", v)
    while len(parts) > 1 and parts[-1].isalpha():
        parts = parts[:-2]
    return "".join(parts).rstrip(" .-/ ")


def _id_value(v: str) -> bool:
    digits = sum(c.isdigit() for c in v)
    letters = sum(c.isalpha() for c in v)
    if digits >= 4:
        return True
    return digits >= 1 and letters >= 1 and len(v.replace(" ", "")) >= 5


# the value written before its label word ("bring your 51207733 driver's license", "AB1234567 passport")
_CUE_AFTER_RE = re.compile(
    r"(?<![\w\-./@])(?P<v>\d{6,20}|(?=[A-Z0-9]*\d)(?=[A-Z0-9]*[A-Z])[A-Z0-9]{6,20})" + _SP + r"+(?i:"
    r"(?:driv(?:er|ing|ers|er['’]s)" + _SP + r"?licen[cs]e|passport|(?:national" + _SP + r")?id(?:entity)?" + _SP
    + r"card|national" + _SP + r"id|tax" + _SP + r"(?:id|number|identification)|social" + _SP
    + r"(?:security|insurance)" + _SP + r"(?:number|no)|licen[cs]e" + _SP + r"(?:number|no))\b)")


def find_cued_values(text: str) -> Iterator[Candidate]:
    """Rule 3: the value after a label word (see the module notes)."""
    if not any(c.isdigit() for c in text):
        return
    for m in _CUE_AFTER_RE.finditer(text):
        v = m.group("v")
        if v.isdigit() or _code_ok(v, text, m.start()):
            yield Candidate(m.start("v"), m.end("v"), "ID_CODE", True, _PRI, "pii_id_cue_after")
    for m in _CUE_RE.finditer(text):
        g = _GAP_RE.match(text, m.end())
        p = g.end() if g else m.end()
        if p - m.end() > 30:
            continue
        if m.group("zip"):
            z = _ZIP_VALUE_RE.match(text, p)
            if z and any(c.isdigit() for c in z.group()):
                yield Candidate(z.start(), z.end(), "ADDRESS", True, _PRI, "pii_zip")
            continue
        if m.group("phone"):
            ph = _PHONE_VALUE_RE.match(text, p)
            if ph:
                v = ph.group().rstrip(" .- ")
                if sum(c.isdigit() for c in v) >= 7 and not _amount_at(text, p, p + len(v)):
                    yield Candidate(p, p + len(v), "PHONE", True, _PRI, "pii_phone_cue")
            continue
        iv = _ID_VALUE_RE.match(text, p)
        if not iv:
            continue
        v = _trim_value(iv.group())
        if not v or not _id_value(v):
            continue
        if m.group("card"):
            if sum(c.isdigit() for c in v) < 4 or any(c.isalpha() for c in v):
                continue
            yield Candidate(p, p + len(v), "CARD", True, _PRI, "pii_card_cue")
            continue
        if _amount_at(text, p, p + len(v)) or re.fullmatch(r"(?:19|20)\d{2}", v):
            continue
        yield Candidate(p, p + len(v), "ID_CODE", True, _PRI, "pii_id_cue")


# ---------------------------------------------------------------------------
# 4. Post codes alone
# ---------------------------------------------------------------------------

_UK_POSTCODE_RE = re.compile(
    r"(?<![\w\-/])(?:[A-PR-UWYZ][A-HK-Y]?\d[A-HJKPSTUW\d]?|GIR)[  ]?\d[ABD-HJLNP-UW-Z]{2}(?![\w\-/])")
_CA_POSTCODE_RE = re.compile(
    r"(?<![\w\-/])[ABCEGHJ-NPRSTVXY]\d[ABCEGHJ-NPRSTV-Z][  \-]?\d[ABCEGHJ-NPRSTV-Z]\d(?![\w\-/])")


def find_postcodes(text: str) -> Iterator[Candidate]:
    """Rule 4: full UK and Canadian post codes alone (see the module notes)."""
    if not any(c.isdigit() for c in text):
        return
    for rx, name in ((_UK_POSTCODE_RE, "pii_postcode_uk"), (_CA_POSTCODE_RE, "pii_postcode_ca")):
        for m in rx.finditer(text):
            yield Candidate(m.start(), m.end(), "ADDRESS", True, _PRI, name)


# ---------------------------------------------------------------------------
# 5. Address lines
# ---------------------------------------------------------------------------

_STREET_TYPES = (
    "Road", "Rd", "Street", "St", "Lane", "Ln", "Drive", "Dr", "Avenue", "Ave", "Av", "Boulevard", "Blvd", "Way",
    "Court", "Ct", "Close", "Crescent", "Cres", "Place", "Pl", "Terrace", "Ter", "Trail", "Trl", "Circle", "Cir",
    "Highway", "Hwy", "Expressway", "Expy", "Freeway", "Fwy", "Parkway", "Pkwy", "Square", "Sq", "Grove",
    "Gardens", "Gdns", "Row", "Mews", "Walk", "Rise", "Hill", "View", "Vale", "Green", "Park", "Marg", "Path",
    "Nagar", "Chowk", "Bypass", "Line", "Loop", "Pike", "Alley", "Plaza", "Ridge", "Bend", "Cove", "Crossing",
    "Heights", "Meadow", "Meadows", "Estate", "Wynd", "Parade", "Promenade", "Quay", "Wharf", "Gate", "Broadway",
    "Causeway", "Esplanade", "Embankment", "Approach", "Drove", "Garth", "Hollow", "Landing", "Orchard", "Passage",
    "Spur", "Turnpike", "Colony", "Bagh", "Peth", "Wadi", "Gali", "Galli", "Salai", "Veedhi", "Vihar", "Enclave",
    "Extension", "Layout",
)
_TYPES_ALT = "|".join(sorted(_STREET_TYPES, key=len, reverse=True))
_DIRS = r"(?:North|South|East|West|Northeast|Northwest|Southeast|Southwest|NE|NW|SE|SW|N|S|E|W)"
_CAP = r"(?:[A-Z][A-Za-zÀ-ɏ'’\-]*|\d{1,3}(?:st|nd|rd|th|ème|e)|[A-Z]\.)"
_STREET = (r"(?:" + _DIRS + _SP + r")?(?:" + _CAP + _SP + r"+){1,4}(?:" + _TYPES_ALT + r")\.?(?:" + _SP + r"+"
           + _DIRS + r"\.?)?(?![\w])")
_STREET0 = r"(?:Street|Road|Lane|Marg|Gali|Galli|Broadway)(?![\w])"  # a street word alone ("Street No. 5")
_UNIT = (r"(?:,?" + _SP + r"*(?:Apt|Apartment|Unit|Suite|Ste|Flat|Floor|Fl|Room|Rm|Bldg|Building|Block|#)\.?"
         + _SP + r"*#?[A-Za-z0-9][\w\-]{0,5})")
_NUM_FIRST_RE = re.compile(
    r"(?<![\w.,/\-#])(?P<num>\d{1,6}[A-Za-z]?(?:[\-/]\d{1,4}[A-Za-z]?)?)" + _SP + r"+(?P<street>" + _STREET + r"|Broadway(?![\w]))"
    + _UNIT + r"?")
_STREET_FIRST_RE = re.compile(
    r"(?<![\w\-])(?P<street>" + _STREET + r"|" + _STREET0 + r")" + _SP + r"*,?" + _SP + r"*(?:#" + _SP + r"?|(?:No|Nr|Number|number|no)\.?:?"
    + _SP + r"*)(?P<num>\d{1,6}[A-Za-z]?)(?![\w])" + _UNIT + r"?")
_NUMBERED_ROAD_RE = re.compile(
    r"(?<![\w\-])(?:(?:Range|Township|Concession|County|Rural|Provincial|State|Private|Forest|Service|Secondary|"
    r"Regional|Municipal|US|Interstate)" + _SP + r"+)?(?:Road|Rd|Highway|Hwy|Route|Rte|Line)" + _SP
    + r"+#?\d{1,4}[A-Z]?(?![\w])" + _UNIT + r"?")
# a street with no number after a word of place ("at the Quillfern Road", "on Larkspur Lane near ..."): only the
# street words that never name a building or a court
_STRONG_TYPES = (r"(?:Road|Rd|Street|Lane|Ln|Avenue|Ave|Drive|Boulevard|Blvd|Highway|Hwy|Expressway|Freeway|Parkway|"
                 r"Marg|Crescent|Terrace|Trail|Bypass|Turnpike)")
_STREET_STRONG = (r"(?:" + _CAP + _SP + r"+){1,3}" + _STRONG_TYPES + r"\.?(?:" + _SP + r"+" + _DIRS + r"\.?)?(?![\w])")
_PLACE_WORD_STREET_RE = re.compile(
    r"(?i:\b(?:at|on|along|off|near|via|onto|opposite|behind|beside|alongside))" + _SP + r"+(?i:the" + _SP
    + r"+)?(?P<street>" + _STREET_STRONG + r")")
# the number after the street name ("Quillfern Road 274", European order)
_STREET_NUM_AFTER_RE = re.compile(
    r"(?<![\w\-])(?P<street>" + _STREET + r")" + _SP + r"+(?P<num>\d{1,5}[A-Za-z]?)(?:" + _UNIT + r")?(?=" + _SP
    + r"*(?:[,.;:)\]\n\r|]|$)|" + _SP + r"+(?:in|at|on|near)\b)")
# a building number after its word ("building number 4417", "near building 12", "Suite 400")
_BUILDING_NUM_RE = re.compile(
    r"(?i:\b(?:building|bldg|house|plot|flat|apt|apartment|unit|suite|ste|door|block|villa|shop|stall)\b\.?)"
    + _SP + r"*(?i:(?:no|nr|num|number)\b\.?" + _SP + r"*)?[:#]?" + _SP + r"*(?P<num>\d{1,6}[A-Za-z]?)(?![\w/.\-]\d|\w)")
# French, Spanish, Italian and German streets written in English texts, street word first ("Rue des Quillfern 88")
_TYPE_FIRST_RE = re.compile(
    r"(?<![\w\-])(?:(?P<pre>\d{1,6}[A-Za-z]?)[  ,]+)?(?P<street>(?:Rue|Chemin|Rang|Allée|Impasse|Côte|Montée|"
    r"Ruelle|Sentier|Calle|Avenida|Strada|Viale|Corso|Via)" + _SP + r"+(?:(?:du|de" + _SP + r"la|de" + _SP
    + r"l['’]|des|de|d['’]|di|del|della|le|la|les|el)" + _SP + r"?)?[A-ZÀ-Þ\d][\w'’\-]*(?:" + _SP
    + r"(?:[A-ZÀ-Þ][\w'’\-]*|de|du|des|la|le))" + r"{0,3})(?:" + _SP + r"+(?P<num>\d{1,5}[A-Za-z]?))?(?![\w])")
_ADDR_CUE_RE = re.compile(
    r"(?i)\b(?:at|on|address|addressed|located|location|resides?|residing|residence|lives?|living|mail(?:ed)?|"
    r"ship(?:ped)?|deliver(?:ed|y)?|send|sent|venue|office|visit|based|situated|headquarters|hq)\b[^\n.;]{0,18}"
    r"\Z")
_CITY = r"(?:[A-Z][A-Za-zÀ-ɏ'’\-]{1,30})(?:" + _SP + r"(?:[A-Z][A-Za-zÀ-ɏ'’\-]{1,30})){0,3}"
_TAIL_CITY_RE = re.compile(r"," + _SP + r"*(?P<city>" + _CITY + r")(?=" + _SP + r"*(?:[,.;:)|\n\r(–—\-]|$|"
                           + _SP + r"(?:\d|[A-Z]{1,2}\d|[A-Z]{2}\b)))")
_TAIL_REGION_RE = re.compile(r"(?:,?" + _SP + r"*(?P<reg>[A-Z]{2})(?![\w]))")
_TAIL_ZIP_RE = re.compile(
    r"(?:,|" + _SP + r"*[–—\-])?" + _SP + r"*(?P<zip>\d{5}(?:-\d{4})?|\d{6}|\d{3}" + _SP + r"\d{3}|"
    r"[A-Z]{1,2}\d[A-Z\d]?" + _SP + r"?\d[A-Z]{2}|[A-Z]\d[A-Z]" + _SP + r"?\d[A-Z]\d)(?![\w\-])")
_FIELD_RE = re.compile(
    r"(?i)(?<![\w])(?P<label>(?:residential|home|mailing|postal|billing|shipping|delivery|street|current|"
    r"permanent|office|business|work|registered|correspondence)?" + _SP + r"?address|street(?:" + _SP
    + r"(?:name|address))?|building" + _SP + r"(?:no\.?|number|#))" + _SP + r"*[:\-–]" + _SP + r"*")
_FIELD_END_RE = re.compile(r"[\n\r|•;]|" + _SP + r"[–—]" + _SP + r"|\.(?:" + _SP + r"|$)|$")
_FIELD_LABEL_INSIDE_RE = re.compile(
    r"(?i)[  ,(–—\-]+(?:zip|zip" + _SP + r"?code|postal" + _SP + r"code|post" + _SP + r"?code|pin" + _SP
    + r"?code|tel|phone|mobile|e-?mail|fax|contact)\b")
_ABBREV_DOT_RE = re.compile(r"(?:\b(?:St|Rd|Ave|Av|No|Nr|Apt|Dr|Mt|Ft|Blvd|Ln|Cres|Pl|Sq|Hwy|Ste|Bldg|Fl|Rm|[A-Z]))\Z")
_NOT_POSTAL_BEFORE_RE = re.compile(r"(?i)(?:e-?mail|ip|web|mac|internet|url|wallet|bitcoin|crypto)[ \u00a0\-]?\Z")
_STOP_CITY = frozenset({"postcode", "zip", "zipcode", "postal", "code", "pin", "pincode", "city", "town", "state",
                        "country", "region", "province", "district", "tel", "phone", "email", "e-mail", "contact",
                        "no", "number", "apt", "unit", "suite", "floor", "building", "block", "sector", "phase",
                        "area", "zone", "landmark", "near", "opposite", "behind", "beside", "next", "attn",
                        "the", "a", "an", "and", "or", "but", "please", "thanks", "thank", "we", "i", "you", "it",
                        "this", "that", "our", "your", "my", "his", "her", "their", "for", "to", "with", "from",
                        "if", "as", "at", "on", "in", "by", "so", "then", "dear", "hi", "hello", "regards"})


def _city_ok(city: str) -> bool:
    first = city.split()[0].lower().strip("'’")
    if first in _STOP_CITY or any(w.lower() in _STOP_CITY for w in city.split()[1:]):
        return False
    return not any(w.lower() in ("street", "road", "lane", "avenue", "drive") for w in city.split()[1:])


def _tail(text: str, e: int) -> int:
    """End of the town, region and post code that follow a street line ``[.., e)`` on the same line."""
    m = _TAIL_CITY_RE.match(text, e)
    if m and _city_ok(m.group("city")):
        e = m.end()
        m2 = _TAIL_CITY_RE.match(text, e)  # a second locality: "..., Brackenmoor, Quillshire"
        if m2 and _city_ok(m2.group("city")) and not re.fullmatch(r"[A-Z]{2}", m2.group("city")):
            e = m2.end()
        r = _TAIL_REGION_RE.match(text, e)
        if r and r.group("reg") not in ("ID", "OR", "IN", "ME", "OK", "OH", "HI"):
            e2 = r.end()
            z = _TAIL_ZIP_RE.match(text, e2)
            if z:
                return z.end()
        z = _TAIL_ZIP_RE.match(text, e)
        if z:
            return z.end()
        return e
    z = _TAIL_ZIP_RE.match(text, e)
    return z.end() if z else e


def find_address_lines(text: str) -> Iterator[Candidate]:
    """Rule 5: street lines with their town and post code (see the module notes)."""
    pr = _PRI
    if any(c.isdigit() for c in text):
        for m in _NUM_FIRST_RE.finditer(text):
            yield Candidate(m.start(), _tail(text, m.end()), "ADDRESS", True, pr, "pii_street")
        for m in _STREET_FIRST_RE.finditer(text):
            end = _tail(text, m.end())
            link = text[m.end("street"):m.start("num")]
            if any(c.isalpha() for c in link):
                # "Kettlewick Street No. 58": two codes, the word "No." stays readable
                yield Candidate(m.start("street"), m.end("street"), "ADDRESS", True, pr, "pii_street_num")
                yield Candidate(m.start("num"), end, "ADDRESS", True, pr, "pii_street_num")
            else:
                yield Candidate(m.start(), end, "ADDRESS", True, pr, "pii_street_num")
        for m in _NUMBERED_ROAD_RE.finditer(text):
            e = _tail(text, m.end())
            if e > m.end() or _ADDR_CUE_RE.search(text, max(0, m.start() - 30), m.start()):
                yield Candidate(m.start(), e, "ADDRESS", True, pr, "pii_numbered_road")
        for m in _STREET_NUM_AFTER_RE.finditer(text):
            yield Candidate(m.start(), _tail(text, m.end()), "ADDRESS", True, pr, "pii_street_num_after")
        for m in _BUILDING_NUM_RE.finditer(text):
            yield Candidate(m.start("num"), _tail(text, m.end()), "ADDRESS", True, pr, "pii_building_num")
    for m in _PLACE_WORD_STREET_RE.finditer(text):
        yield Candidate(m.start("street"), _tail(text, m.end()), "ADDRESS", True, pr, "pii_street_place")
    for m in _TYPE_FIRST_RE.finditer(text):
        if m.group("pre") or m.group("num") or _ADDR_CUE_RE.search(text, max(0, m.start() - 30), m.start()):
            yield Candidate(m.start(), _tail(text, m.end()), "ADDRESS", True, pr, "pii_street_type_first")
    for m in _FIELD_RE.finditer(text):
        if _NOT_POSTAL_BEFORE_RE.search(text, max(0, m.start() - 10), m.start()):
            continue  # "e-mail address:", "IP address:": not a postal address
        p = m.end()
        end = len(text)
        for f in _FIELD_END_RE.finditer(text, p):
            if text[f.start():f.start() + 1] == "." and _ABBREV_DOT_RE.search(text, max(p, f.start() - 4),
                                                                              f.start()):
                continue  # "12 St. John's Road": the dot of an abbreviation
            end = f.start()
            break
        cut = _FIELD_LABEL_INSIDE_RE.search(text, p, end)
        if cut:
            end = cut.start()  # "Address: 12 Quillfern Road, Dunbrook - ZIP 99999": the label word stays readable
        value = text[p:end].rstrip(" ,  –—-")
        if not value or len(value) > 90 or not value[:1].isalnum():
            continue
        label = m.group("label").lower()
        if label.startswith("building"):
            n = re.match(r"\d{1,6}[A-Za-z]?(?![\w])", value)
            if n:
                yield Candidate(p, p + n.end(), "ADDRESS", True, pr, "pii_field_building")
            continue
        if label.startswith("street") and not label.endswith("address"):
            if re.fullmatch(r"(?:" + _CAP + _SP + r"*){1,6}", value) and value[:1].isupper():
                yield Candidate(p, p + len(value), "ADDRESS", True, pr, "pii_field_street")
            continue
        if any(c.isdigit() for c in value) and value[:1].isalnum():
            yield Candidate(p, p + len(value), "ADDRESS", True, pr, "pii_field_address")


DETECTORS_PII_EN = (find_digit_chains, find_code_tokens, find_cued_values, find_postcodes, find_address_lines)
for _f in DETECTORS_PII_EN:
    _f.langs = ("en",)  # type: ignore[attr-defined]
    _f.canary = False  # type: ignore[attr-defined]
