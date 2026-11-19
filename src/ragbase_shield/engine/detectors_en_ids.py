"""English identifiers announced by a label (v0.4.5, group "ids").

Registered from ``detectors.py`` (one line at its end), after ``detectors_ids``. Every function here carries
``langs = ("en",)``: it runs only on a text detected as English, so French output cannot move. It also stands down
on a text with French accented letters that reads as French (an unsure text can fall back to an English locale
default). Bare "title", "plate" and "reg" need context (see ``_tbare_ok``, ``_PLATE_CUE_RE``, ``_V["regbare"]``),
and card brands are matched with their capital letter. Every rule reads a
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

Round 2 labels (``_LABEL_R2_RE``, detector ``find_en_labelled_ids_r2``, out of the canary), with their sources:

- Land and filing records: US county recorders (document, instrument, recording and reception numbers; "recorded
  as / under ... no."; a bare "doc" or "instrument" only before the "year-sequence" shape "2019-0123456"); county
  assessors (APN, Cook County PIN, parcel and property ids); folios of Land and Property Services NI ("AR12345L"),
  Tailte Eireann ("12345F") and Florida county rolls; UCC Article 9 financing statement file numbers.
- Registers and licences: the Charity Commission for England and Wales (6 or 7 digits), the Charity Commission for
  Northern Ireland ("NIC" + 6 digits), OSCR ("SC" + 6 digits), the Irish Charities Regulator (RCN, CHY); FMCSA
  (USDOT number, MC docket); state licences and permits of any issuer ("Lic. No.", "license #", "permit number");
  FCA firm reference numbers; certificates of registration and Acas early conciliation certificates
  ("R123456/26/01"); DAERA and Irish herd numbers, flock numbers, RPA CPH ("12/345/6789") and SBI numbers; HMRC
  and EU EORI numbers; the CMS NPI and the DEA registration number.
- Accounts: NS&I holder numbers, share registrar references, building society roll numbers, a 9-digit number after
  "routing", "ABA" or "RTN" (the cue names it; no check digit needed).
- Vehicles: a US plate after "tag" (bare "tag" only after a state or "licence"), commercial and other driver
  licences ("CDL", "D/L", "operator's licence", "learner's permit").
- Gaps: dot leaders of forms ("DL # ....... 12345678") and a holder's name with ":" inside a bracket.
Each family has a fewest-digits floor (``_R2_MIN_DIGITS``), so a page, a count or a year after the word stays.

Kinds: the existing families only. ID_CODE for company, title, vehicle, passport, licence, PPS, EIN, UTR and
professional numbers; VAT for VAT numbers; ACCOUNT_NUMBER for sort codes and account numbers; USERNAME for logins;
CARD for card fragments. A value is taken whole or not at all.
"""
from __future__ import annotations

import re
from functools import lru_cache
from typing import Iterable, Iterator, Optional

from . import detectors as det
from .detectors import Candidate

__all__ = ["DETECTORS_EN_IDS", "find_en_labelled_ids", "find_en_labelled_ids_r2", "find_en_shaped_ids", "vin_check_ok",
           "uk_licence_date_ok"]

# A labelled value ranks over a bare 9-digit SIREN or routing shape and over the bare-noun cue rules of
# ``detectors_ids`` (a label names the kind), under an e-mail or an IBAN.
_PRI = 9
_DET = "en_label_id"

_S = r"[  ]"  # one space inside a label

# ---------------------------------------------------------------------------
# Labels. One alternation, one named group per family; matched only where a stem occurs (``_scan_at_stems``).
# ---------------------------------------------------------------------------

_MARK = r"(?:numbers|number|nos\.?|no\.?|num\.?|nr\.?|#|id)"
_LABEL_RE = re.compile(
    r"(?i)(?<![\w/])(?:"
    # company numbers
    r"(?P<co>(?:company|companies" + _S + r"house)(?:" + _S + r"registration|" + _S + r"reg\.?)?" + _S + _MARK
    + r"|companies" + _S + r"house"  # round 2: "registered at Companies House (no. FC012345)"
    + r"|co\.(?:" + _S + r"reg\.?)?" + _S + r"(?:no\.?|number)"  # "Co. No.", "Co. Reg. No." (letterheads)
    + r"|registered" + _S + r"(?:company" + _S + r")?(?:number|no\.?)"
    + r"|(?-i:LLP)" + _S + r"(?:registration" + _S + r")?(?:number|no\.?)"
    + r"|(?-i:CRN)"
    + r"|registered" + _S + r"in" + _S + r"(?:England(?:" + _S + r"(?:and|&)" + _S + r"Wales)?|Wales|Scotland|"
    r"Northern" + _S + r"Ireland|(?:the" + _S + r")?Republic" + _S + r"of" + _S + r"Ireland|Ireland))"
    r"|(?P<cro>(?-i:CRO)(?:" + _S + r"(?:registration" + _S + r")?(?:number|no\.?))?"
    r"|compan(?:y|ies)" + _S + r"registration" + _S + r"office(?:" + _S + r"(?:number|no\.?))?)"
    # VAT
    r"|(?P<vat>(?-i:VAT)(?:" + _S + r"(?:reg(?:istration)?\.?|registered))?(?:" + _S + r"(?:number|no\.?|#|id))?"
    r"|value" + _S + r"added" + _S + r"tax" + _S + r"(?:registration" + _S + r")?(?:number|no\.?))"
    # HM Land Registry
    r"|(?P<title>title" + _S + r"(?:numbers|number|nos\.?|no\.?)|land" + _S + r"registry" + _S + r"title)"
    r"|(?P<tbare>title)"
    # vehicles (VRM and VRN: the DVLA terms for a registration mark)
    r"|(?P<veh>(?:vehicle" + _S + r")?registration(?:" + _S + r"(?:number" + _S + r"plate|number|no\.?|mark|plate))?"
    r"|(?:vehicle|car|van)" + _S + r"reg\.?(?:" + _S + r"(?:no\.?|number|mark))?"
    r"|reg\.(?:" + _S + r"(?:no\.?|number|mark))?|reg" + _S + r"(?:no\.?|number|mark)|(?-i:VRM|VRN)"
    r"|(?:number|licen[cs]e)" + _S + r"plate)"
    r"|(?P<regbare>reg)"  # bare "reg": only a DVLA or Irish mark shape follows (see _V["regbare"])
    r"|(?P<plate>plate(?:" + _S + r"(?:number|no\.?))?)"
    r"|(?P<vin>(?-i:VIN)|vehicle" + _S + r"identification" + _S + r"(?:number|no\.?)|chassis" + _S + r"(?:number|no\.?))"
    # bank details
    r"|(?P<sort>sort[  \-]?code|(?-i:NSC)|national" + _S + r"sort" + _S + r"code)"
    r"|(?P<acc>acc\.(?:" + _S + r"(?:no\.?|number))?|acc" + _S + r"(?:no\.?|number)|account" + _S + r"no\.?)"
    # personal ids
    r"|(?P<pass>passports?(?:" + _S + r"(?:numbers|number|nos\.?|no\.?|#|num\.?))?)"
    r"|(?P<dl>driv(?:ing|er['’]?s?)" + _S + r"licen[cs]e(?:" + _S + r"(?:number|no\.?|#))?|(?-i:DL)" + _S + r"?(?:#|no\.?|number))"
    r"|(?P<pps>(?-i:PPSN?)(?:" + _S + r"(?:number|no\.?))?|personal" + _S + r"public" + _S + r"service" + _S + r"(?:number|no\.?))"
    r"|(?P<ein>(?-i:F?EIN|TIN)|employer" + _S + r"identification" + _S + r"(?:number|no\.?)"
    r"|employer" + _S + r"id(?:" + _S + r"(?:no\.?|number))?"
    r"|(?:federal" + _S + r")?tax" + _S + r"(?:id|identification" + _S + r"(?:number|no\.?)))"
    r"|(?P<utr>(?-i:UTR)|unique" + _S + r"taxpayer" + _S + r"reference)"
    # professional numbers
    r"|(?P<bar>(?:state" + _S + r")?bar" + _S + r"(?:roll" + _S + r"|registration" + _S + r")?(?:number|no\.?|#|id)"
    r"|state" + _S + r"bar" + _S + r"of(?:" + _S + r"[A-Z][a-z]+){1,3}" + _S + r"(?:number|no\.?|#)"
    r"|(?-i:ARDC|SBN|BBO)(?:" + _S + r"(?:number|no\.?|#))?|attorney" + _S + r"registration" + _S + r"(?:number|no\.?))"
    r"|(?P<sra>(?-i:SRA)" + _S + r"(?:id|number|no\.?|#|registration" + _S + r"number)"
    r"|solicitors" + _S + r"regulation" + _S + r"authority(?:" + _S + r"(?:id|number|no\.?|#))?)"
    r"|(?P<notary>(?:notary(?:" + _S + r"public)?|commission)" + _S + r"(?:registration" + _S + r")?(?:number|no\.?|#|id))"
    # logins
    r"|(?P<login>log[\-]?in|logon|user" + _S + r"?name|user" + _S + r"id)"
    r")(?![\w])"
)
_STEMS = ("compan", "registered", "llp", "crn", "cro", "vat", "value", "state", "title", "land", "regist", "reg", "vrm",
          "vrn", "plate", "vin", "vehicle", "chassis", "sort", "nsc", "national", "acc", "passport", "driv", "dl", "pps",
          "personal", "ein", "employer", "tax", "utr", "unique", "bar", "ardc", "sbn", "bbo", "attorney", "sra",
          "notary", "commission", "log", "user", "co. no", "co. reg", "car reg", "van reg", "solicitors regulation")
_CASED_STEMS = ("TIN",)  # "tin" lower-cased is inside too many words ("setting", "continue")

# Round 2 (0.4.5): land and filing records, registers and licences, accounts, vehicles. A pattern of its own: its
# detector stays out of the canary (``canary = False``), so a French dossier's guard_output is the 0.4.4 one.
_LABEL_R2_RE = re.compile(
    r"(?i)(?<![\w/])(?:"
    # US county recorders: a document, instrument, recording or reception number ("Instr. No.", "Doc #",
    # "recorded as document no.", "recorded under instrument number").
    r"(?P<rec>(?:document|doc\.?|instrument|instr\.?|inst\.?|recording|reception|recorder['’]?s|filing)" + _S
    + r"?(?:" + _MARK + r")"
    r"|recorded(?:" + _S + r"(?:on|in|at)" + _S + r"[\w ,.]{1,40}?)?" + _S + r"(?:as|under)(?:" + _S
    + r"(?:document|doc\.?|instrument|instr\.?|entry))?(?:" + _S + r"(?:" + _MARK + r"))?)"
    # a bare record word: only the recorder "year-sequence" shape follows ("doc 2019-0123456", see _V["recbare"])
    r"|(?P<recbare>doc(?:ument)?|instrument|instr\.)"
    # assessor's parcel numbers, Cook County PINs, property ids
    r"|(?P<apn>(?-i:APN|A\.P\.N\.?|PIN|PID)(?:" + _S + r"(?:" + _MARK + r"))?"
    r"|assessor['’]?s" + _S + r"parcel(?:" + _S + r"(?:" + _MARK + r"))?"
    r"|(?:tax" + _S + r")?parcel" + _S + r"(?:identification" + _S + r"(?:number|no\.?)|" + _MARK + r")"
    r"|property" + _S + r"(?:identification" + _S + r"(?:number|no\.?)|id(?:" + _S + r"(?:number|no\.?))?))"
    # land registry folios (Northern Ireland LPS, Ireland Tailte Eireann, Florida county property folios)
    r"|(?P<folio>folios?(?:" + _S + r"(?:" + _MARK + r"))?)"
    # UCC financing statements (Article 9: the filing office number of the initial statement)
    r"|(?P<ucc>(?:(?-i:UCC)(?:[\-  ]?[13])?(?:" + _S + r"financing" + _S + r"statement)?|financing" + _S
    + r"statement)(?:" + _S + r"(?:file|filing))?(?:" + _S + r"(?:" + _MARK + r"))?)"
    # charities: Charity Commission (England and Wales, Northern Ireland), OSCR, the Irish Charities Regulator
    r"|(?P<charity>(?:registered" + _S + r")?charity(?:" + _S + r"(?:registration|reg\.?|registered))?(?:" + _S
    + r"(?:" + _MARK + r"))?|(?-i:OSCR|RCN|CHY)(?:" + _S + r"(?:" + _MARK + r"))?)"
    # FMCSA: USDOT number, MC docket number
    r"|(?P<dot>(?-i:USDOT|US" + _S + r"?DOT|U\.S\." + _S + r"?DOT|DOT)(?:" + _S + r"(?:" + _MARK + r"))?"
    r"|(?-i:MC|FMCSA)" + _S + r"(?:" + _MARK + r"))"
    # licences and permits of any issuer ("Lic. No.", "license #", "TX Lic. No.", "permit number")
    r"|(?P<lic>(?:lic(?:en[cs]e)?\.?|licen[cs]e|permit)" + _S + r"?(?:" + _MARK + r"))"
    # FCA firm reference number, SRA firm number
    r"|(?P<firm>firm" + _S + r"(?:reference" + _S + r")?(?:" + _MARK + r")|(?-i:FRN))"
    # certificates of registration, Acas early conciliation certificates
    r"|(?P<cert>(?:(?-i:EC|Acas|ACAS)" + _S + r"|early" + _S + r"conciliation" + _S + r")?certificate(?:" + _S
    + r"of" + _S + r"(?:registration|authority))?(?:" + _S + r"(?:" + _MARK + r"))?)"
    # farm holdings: herd and flock numbers, CPH (county parish holding), SBI (Rural Payments Agency)
    r"|(?P<herd>(?:herd|flock)(?:" + _S + r"(?:" + _MARK + r"|mark))?|holding" + _S + r"(?:" + _MARK + r")"
    r"|(?-i:CPH|SBI)(?:" + _S + r"(?:" + _MARK + r"))?|county" + _S + r"parish" + _S + r"holding(?:" + _S
    + r"(?:" + _MARK + r"))?|single" + _S + r"business" + _S + r"identifier)"
    # bond and share holder numbers (NS&I holder number, registrar shareholder reference)
    r"|(?P<holder>(?:bond|share)?holder['’]?s?" + _S + r"(?:reference|" + _MARK + r"))"
    # building society roll numbers (a savings account named by the society's roll)
    r"|(?P<roll>roll" + _S + r"(?:" + _MARK + r"))"
    # customs (EORI, HMRC and EU), health (NPI of CMS, DEA registration) numbers
    r"|(?P<eori>(?-i:EORI)(?:" + _S + r"(?:" + _MARK + r"))?)"
    r"|(?P<npi>(?-i:NPI|DEA)(?:" + _S + r"(?:registration" + _S + r")?(?:" + _MARK + r"))?)"
    # US routing transit numbers by their cue word (a cue needs no check digit)
    r"|(?P<routing>routing(?:" + _S + r"(?:and" + _S + r")?transit)?(?:" + _S + r"(?:" + _MARK + r"))?"
    r"|(?-i:ABA|RTN)(?:" + _S + r"routing)?(?:" + _S + r"(?:" + _MARK + r"))?|transit" + _S + r"(?:number|no\.?))"
    # US licence plates: "tag" (a bare "tag" needs a state or "licence" before it)
    r"|(?P<tag>(?:licen[cs]e" + _S + r"|plate" + _S + r")?tag(?:" + _S + r"(?:" + _MARK + r"))?)"
    # commercial and other driver licences ("CDL", "D/L", "operator's licence", "learner's permit")
    r"|(?P<cdl>(?-i:CDL|D/L)(?:" + _S + r"?(?:" + _MARK + r"))?|commercial" + _S + r"driv(?:ing|er['’]?s?)" + _S
    + r"licen[cs]e(?:" + _S + r"(?:" + _MARK + r"))?|operator['’]?s" + _S + r"licen[cs]e(?:" + _S + r"(?:" + _MARK
    + r"))?|learner['’]?s" + _S + r"permit(?:" + _S + r"(?:" + _MARK + r"))?)"
    r")(?:(?<=#)|(?![\w]))"  # "Lic. #0B12345": a "#" may touch its value
)
_STEMS_R2 = ("doc", "instr", "inst", "recording", "reception", "recorde", "filing", "apn", "a.p.n", "pin", "pid",
             "assessor", "parcel", "property", "folio", "ucc", "financing", "charit", "registered", "oscr", "rcn",
             "chy", "dot", "mc", "fmcsa", "lic", "permit", "firm", "frn", "certificate", "ec ", "acas", "early",
             "herd", "flock", "holding", "cph", "sbi", "county parish", "single business", "holder", "routing",
             "aba", "rtn", "transit", "tag", "cdl", "d/l", "commercial", "operator", "learner", "roll", "eori", "npi",
             "dea")

# Gap words between a label and its value. "registered in England and Wales under company number" needs the
# company words; other labels take the short markers only. "are" / "were": plural labels ("company numbers are").
_GAP_WORDS = frozenset({"no", "no.", "nos", "nos.", "nr", "nr.", "num", "num.", "number", "is", "was", "are", "were",
                        "id"})
_GAP_WORDS_CO = _GAP_WORDS | {"under", "with", "as", "company", "registered", "registration", "reg", "reg.",
                              "companies", "house", "the"}
# "|" is a table cell edge ("| Company no. | 01234567 |"). "," is a gap only after a company or SRA label
# ("Registered in England and Wales, No. 01234567"; "Solicitors Regulation Authority, number 612345").
_GAP_TOKEN_RE = re.compile(
    r"[ \t ]*(?:(?P<p>[:#=(\[|])|(?P<c>,)|(?P<d>[\-–](?=[ \t ]))"
    # round 2: a holder's name with ":" inside a bracket ("driver's licence (Maria: B1234567)", the name stays
    # readable), and dot leaders of a form ("DL # ........ 12345678")
    r"|(?P<n>[A-ZÀ-Þ][^\W\d_]{1,20}(?:[ \-][A-ZÀ-Þ][^\W\d_]{1,20})?:)"
    r"|(?P<w>[A-Za-z]+\.?)|(?P<l>(?:\.[  ]?){2,80}|…{1,40}|_{2,80}))")
_COMMA_GROUPS = frozenset({"co", "sra"})
_SP = " \t "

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
    # DVLA current "AB12 CDE", prefix "A123 BCD", suffix "ABC 123D"; Northern Ireland "ABZ 1234": the 2-letter NI
    # code always holds I or Z, so "ISO 9001", "NMS 611" and "TBC 2026" are refused; Irish "241-D-12345".
    "veh": r"(?:[A-Z]{2}\d{2}" + _S + r"?[A-Z]{3}|[A-Z]\d{1,3}" + _S + r"?[A-Z]{3}|[A-Z]{3}" + _S + r"?\d{1,3}[A-Z]"
           r"|[A-HJ-PR-Y](?:[A-Z][IZ]|[IZ][A-Z])" + _S + r"?\d{1,4}"
           r"|\d{2,3}[\-  ][A-Z]{1,2}[\-  ]\d{1,6})",
    # after a bare "reg": only the DVLA current and prefix marks and the dashed Irish mark
    "regbare": r"(?:[A-Z]{2}\d{2}" + _S + r"?[A-Z]{3}|[A-Z]\d{1,3}" + _S + r"?[A-Z]{3}|\d{2,3}-[A-Z]{1,2}-\d{1,6})",
    # US plates: 5 to 8 capitals and digits, or two parts with one dash ("ABC-1234"); at least one letter and digit
    "plate": r"(?=[A-Z0-9\-]{0,8}\d)(?=[A-Z0-9\-]{0,8}[A-Z])(?:[A-Z0-9]{5,8}|[A-Z0-9]{2,4}-[A-Z0-9]{3,4})",
    "vin": r"[A-Z0-9]{17}",
    "sort": r"\d{2}(?P<sep>[\-  ]?)\d{2}(?P=sep)\d{2}",
    "acc": r"\d{6,12}",
    "pass": r"[A-Z]{0,2}\d{6,9}",
    "dl": r"(?:[A-Z9]{5}\d{6}[A-Z9]{2}\d[A-Z]{2}|[A-Z]{0,2}\d[\d\-]{4,16}\d)",
    "pps": r"\d{7}[A-W][A-IW]?",
    "ein": r"\d{2}-\d{7}",
    "utr": r"\d{5}" + _S + r"?\d{5}",
    "bar": r"\d{4,8}",
    "sra": r"\d{5,7}",
    "notary": r"(?:\d{2}[A-Z]{2}\d{7}|[A-Z]{1,3}" + _S + r"\d{5,8}|[A-Z0-9]{0,4}\d{4,10})",  # Florida "GG 123456"
    # round 2 (minimum digit counts in _R2_MIN_DIGITS)
    "rec": r"(?:[A-Z]{1,3}-?)?\d[\d\-]{3,16}\d",
    "recbare": r"(?:19|20)\d{2}-\d{6,8}",
    "apn": r"\d{2,4}(?:[\-.]\d{1,6}){1,5}|\d{6,14}",
    "folio": r"[A-Z]{1,3}\d{2,7}[A-Z]{0,2}|\d{2,4}(?:-\d{2,4}){2,4}|\d{2,7}[FL]|\d{5,10}",  # Irish "12345F"
    "ucc": r"[A-Z]{0,2}\d[\d\-]{4,18}\d",
    "charity": r"(?:NIC|SC)\d{6}|CHY" + _S + r"?\d{4,6}|\d{4,8}(?:-\d{1,2})?",
    "dot": r"\d{5,8}",
    # issuers mix letters and digits ("ME-41177", "0B12345", "AB 123456"); at least 5 digits (_R2_MIN_DIGITS)
    "lic": r"[A-Z]{1,3} \d[\d\-]{3,14}[\dA-Z]|(?=[A-Z\-]{0,4}\d)[A-Z0-9][A-Z0-9\-]{3,16}[A-Z0-9]",
    "firm": r"\d{5,7}",
    "cert": r"[A-Z]{1,3}\d{4,8}(?:/\d{2,4}){1,3}|(?:[A-Z]{1,3}-?)?\d[\d\-/]{3,18}\d",
    "herd": r"\d{2}/\d{3}/\d{4}|[A-Z]{0,3}" + _S + r"?\d{5,9}",
    "holder": r"[A-Z]{0,3}\d{6,12}",
    "roll": r"[A-Z0-9][A-Z0-9/\-.]{4,18}[A-Z0-9]",
    "eori": r"[A-Z]{2}\d{9,15}",
    "npi": r"\d{10}|[A-Z]{2}\d{7}",
    "routing": r"\d{9}",
    "tag": r"[A-Z0-9]{2,4}[\-  ][A-Z0-9]{2,4}|[A-Z0-9]{5,8}",
}
_V["cdl"] = _V["dl"]
# Round 2: fewest digits in a value of each new family (a short number after these words is a count or a page).
_R2_MIN_DIGITS = {"rec": 5, "apn": 6, "folio": 3, "ucc": 6, "charity": 4, "dot": 5, "lic": 5, "firm": 5, "cert": 5,
                  "herd": 5, "holder": 6, "routing": 9, "cdl": 5, "roll": 5, "eori": 9, "npi": 7}
_V_RE = {k: re.compile(r"(?:" + v + r")" + _END) for k, v in _V.items()}
_V_RE["login"] = re.compile(r"[a-z0-9][a-z0-9._\-]{1,30}[a-z0-9](?![\w@])")

# English word endings: a letters-only login that ends like this is an ordinary word ("login required").
_WORD_ENDINGS = ("ed", "ing", "ly", "tion", "sion", "ment", "ness", "ful", "able", "ible", "ity", "ance", "ence")

# A USPS two-letter state code before a state licence number ("Driver's License: TX 12345678"); the code stays
# readable, only the number is taken.
_STATE_CODE_RE = re.compile(r"(?P<st>[A-Z]{2})[  ]")
# Before a bare "plate": a USPS Publication 28 state name or code, or "licence / license / number / tag".
_PLATE_CUE_RE = re.compile(
    r"(?:(?<![\w])(?:" + "|".join(re.escape(s) for s in det._US_STATE_NAMES) + r"|"
    + "|".join(sorted(det._US_STATE_ABBR)) + r")|(?i:(?<![\w])(?:licen[cs]e|number|tag)))[  ]$")
# Land words near a bare "title" (HM Land Registry context).
_LAND_RE = re.compile(r"(?i)(?<![\w])(?:land|property|freehold|leasehold|registered|registry|office" + _S
                      + r"cop(?:y|ies)|transfer|boundary|conveyanc\w*)(?![\w])")
# A list of values after one label: "07123456 and 07123457", "GM123456, GM123457".
_LIST_SEP_RE = re.compile(r"(?:,[  ]*(?:(?i:and)[  ]+)?|[  ]+(?i:and)[  ]+)")  # "AND" too


@lru_cache(maxsize=1)
def _english_word():
    from . import locale as lc

    return lambda tok: lc.dictionary_word(tok, "en")


# Merge 0.4.5 (speed): both English id detectors ask this question for the same text, one after the other. One
# slot keeps the last text and its answer as ONE tuple: a reader takes the tuple once, so another thread that
# writes the slot at the same time can never give it the answer of a different text. The text is compared by
# identity ("is"), and the slot holds a reference to it, so a new text can never look like the old one.
_LAST_FRENCH: list = [None]


def _french_text(text: str) -> bool:
    """A text with French accented letters that reads as French when French is the default. The English rules
    then do not run, even when the document language fell back to an English locale default."""
    from . import locale as lc

    last = _LAST_FRENCH[0]
    if last is not None and last[0] is text:
        return last[1]
    if lc._FR_ACCENTED.isdisjoint(text):
        got = False
    else:
        got = lc.detect_language(text, default="fr") == "fr"
    _LAST_FRENCH[0] = (text, got)
    return got


def _value_after(text: str, pos: int, group: str) -> Optional[tuple[int, int]]:
    """(start, end) of the value of ``group`` after a label ending at ``pos``: gap markers and words on the same
    line ("(no.", ":", "| ", "number is", "under company number"), then the value. One line break is allowed when
    the label or its ":" ends the line ("Company number\\n01234567", "Passport\\nNo. 123456789")."""
    words = _GAP_WORDS_CO if group == "co" else _GAP_WORDS
    rx = _V_RE[group]
    n = len(text)
    p = pos
    nl_ok = True  # a label that ends its line may have its value on the next line
    nl_used = False
    state_used = False
    after_bracket = False
    for _ in range(7):
        q = p
        while q < n and text[q] in _SP:
            q += 1
        if q < n and text[q] == "\n" and nl_ok and not nl_used:
            q += 1
            while q < n and text[q] in _SP:
                q += 1
            p = q
            nl_used = True
        nl_ok = False
        m = rx.match(text, q)
        if m:
            return m.start(), m.end()
        if group in ("dl", "cdl") and not state_used:
            st = _STATE_CODE_RE.match(text, q)
            if st and st.group("st") in det._US_STATE_ABBR:
                state_used = True
                p = st.end()
                continue
        g = _GAP_TOKEN_RE.match(text, p)
        if not g:
            return None
        if g.group("n") is not None:
            word = g.group("n")[:-1]
            if word.lower() in words:  # "No:" is a marker and a colon, not a name
                p = g.start("n") + len(word)
                nl_ok = False
                continue
            if not after_bracket:
                return None
        after_bracket = g.group("p") == "("
        if g.group("w") is not None and g.group("w").lower() not in words:
            return None
        if g.group("c") is not None and group not in _COMMA_GROUPS:
            return None
        nl_ok = g.group("p") == ":"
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
    return rest == "" or rest[0] in ").,;:|\n\r" or rest.strip(_SP) == ""


def _shape(value: str) -> str:
    return "".join("9" if c.isdigit() else "A" if c.isalpha() else c for c in value)


# Round 2: lists of land and filing records ("folios AB1234L and AB1235", "Document Nos. 2019-0123456 and
# 2020-0012345") keep the letter prefix and the separators, not always the same length.
_LOOSE_LISTS = frozenset({"title", "folio", "rec", "recbare", "apn", "ucc"})


def _list_key(value: str) -> tuple:
    head = value[:len(value) - len(value.lstrip("ABCDEFGHIJKLMNOPQRSTUVWXYZ"))]
    return head, "".join(c for c in value if not c.isalnum())


def _value_ok(text: str, s: int, e: int, group: str) -> bool:
    value = text[s:e]
    if group in ("veh", "plate", "regbare", "tag") and value.isdigit():
        return False
    if group == "tag" and not any(c.isdigit() for c in value):
        return False
    if sum(c.isdigit() for c in value) < _R2_MIN_DIGITS.get(group, 0):
        return False
    if group == "vin" and sum(c.isdigit() for c in value) < 4:
        return False
    if det._is_amount(text, s, e) or _YEAR_RE.fullmatch(value):
        return False
    if group != "sort" and det._DATE_SHAPE_RE.fullmatch(value):
        return False  # "12-03-2019" is a date; a sort code ("12-34-56") is named by its own label
    return True


def _tbare_ok(text: str, ls: int, le: int) -> bool:
    """A bare "title" names a land title only inside brackets ("(title AB123456)") or with a land word in the
    160 characters around it; never in a "Title:" document field."""
    q = le
    while q < len(text) and text[q] in _SP:
        q += 1
    if q < len(text) and text[q] == ":":
        return False
    if text[ls - 1:ls] == "(":
        return True
    return _LAND_RE.search(text, max(0, ls - 160), min(len(text), le + 160)) is not None


# Card brands are proper names: written with their capital ("visa" is an immigration permit, "discover" a verb).
_BRAND = (r"(?:Visa|VISA|Mastercard|MasterCard|MASTERCARD|Master" + _S + r"[Cc]ard|Amex|AMEX|American" + _S
          + r"Express|Discover|DISCOVER|Maestro|MAESTRO)")
_CARD_START = r"(?:" + _BRAND + r"|(?i:card))"
_CARD_CHAIN_WORD = r"(?i:debit|credit|card|number|no\.?)"
_CARD_REAL_RE = re.compile(r"(?i)(?<![\w])(?:card|debit|credit)(?![\w])")
# "Visa ending 1234", "debit card ending in 1234", "Mastercard number ending 1234", "card, last four digits 1234",
# "Visa **** 6390", "Mastercard xxxx-xxxx-xxxx-5100", "Amex ending in x1004". Only card words (at most 3) between
# the brand and "ending" ("the credit period ending 2026" is not a card).
_CARD_LAST4_RE = re.compile(
    r"(?<![\w])(?P<w>" + _CARD_START + r"(?:[  ]" + _CARD_CHAIN_WORD + r"){0,3}),?[  ]"
    r"(?:(?i:ending(?:" + _S + r"in)?|last" + _S + r"(?:four|4)(?:" + _S + r"digits)?)[  :]*[xX]?"
    r"|(?P<mask>(?:[*•xX]{2,4}[  \-]?){1,4}))"
    r"(?P<v>\d{4})(?![\w/\-])"
)
_CARD_EXP_RE = re.compile(
    r"(?i)(?<![\w])(?:exp\.?|expiry(?:" + _S + r"date)?|expires|expiration(?:" + _S + r"date)?|valid" + _S
    + r"thru|valid" + _S + r"until)"
    r"[  :]*(?P<v>(?:0[1-9]|1[0-2])/(?:\d{2}|20\d{2}))(?![\w/])"
)
_CARD_CTX_RE = re.compile(r"(?<![\w])" + _CARD_START + r"(?![\w])")  # a card word before an expiry date


def find_en_labelled_ids(text: str) -> Iterator[Candidate]:
    """Identifiers named by an English label (see the module docstring)."""
    if _french_text(text):
        return
    yield from _labelled(text, det._scan_at_stems(_LABEL_RE, text, _STEMS, _CASED_STEMS))
    yield from _card_fragments(text)


def find_en_labelled_ids_r2(text: str) -> Iterator[Candidate]:
    """Round 2 labels (``_LABEL_R2_RE``): land and filing records, registers, licences, accounts, plates."""
    if _french_text(text) or not any(c.isdigit() for c in text):
        return
    yield from _labelled(text, det._scan_at_stems(_LABEL_R2_RE, text, _STEMS_R2))


def _labelled(text: str, labels: Iterable["re.Match[str]"]) -> Iterator[Candidate]:
    has_digit = any(c.isdigit() for c in text)
    for lab in labels:
        group = lab.lastgroup
        if group is None or (group != "login" and not has_digit):
            continue
        if group == "tbare" and not _tbare_ok(text, lab.start(), lab.end()):
            continue
        if group == "plate" and lab.group("plate").lower() == "plate":
            if not _PLATE_CUE_RE.search(text[max(0, lab.start() - 40):lab.start()]):
                continue  # "the plate EX2019 in the drawings": no state, no "licence / number / tag" before it
        if group == "tag" and lab.group("tag").lower() == "tag":
            if not _PLATE_CUE_RE.search(text[max(0, lab.start() - 40):lab.start()]):
                continue  # "the price tag 2026A": a bare "tag" is a plate only after a state or "licence"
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
        if not _value_ok(text, s, e, group):
            continue
        kind = ("VAT" if group == "vat" else "ACCOUNT_NUMBER" if group in ("sort", "acc", "holder", "routing", "roll")
                else "ID_CODE")
        yield Candidate(s, e, kind, True, _PRI, _DET)
        # a list after one label: the next values must have the same layout as the first (one register, one format);
        # land records only need the same letter prefix ("folios AB1234L and AB1235": a leasehold letter may differ)
        rx, shape = _V_RE[group], _shape(value)
        for _ in range(10):
            sep = _LIST_SEP_RE.match(text, e)
            if not sep:
                break
            m = rx.match(text, sep.end())
            if not m or not _value_ok(text, m.start(), m.end(), group):
                break
            if (_list_key(m.group()) != _list_key(value) if group in _LOOSE_LISTS
                    else _shape(m.group()) != shape):
                break
            s, e = m.start(), m.end()
            yield Candidate(s, e, kind, True, _PRI, _DET)


def _card_fragments(text: str) -> Iterator[Candidate]:
    low = text.lower()
    if "ending" in low or "last" in low or "xx" in low or "**" in text or "••" in text:
        for m in _CARD_LAST4_RE.finditer(text):
            if (m.group("mask") is None and _YEAR_RE.fullmatch(m.group("v"))
                    and not _CARD_REAL_RE.search(m.group("w"))):
                continue  # "Visa ending 2027": a year, unless the words say card, debit or credit
            yield Candidate(m.start("v"), m.end("v"), "CARD", True, _PRI, _DET)
    if "/" in text and ("exp" in low or "valid" in low):
        for m in _CARD_EXP_RE.finditer(text):
            # the card word may stand on the line before ("Card: Visa\nExpiry: 04/29"), at most 80 characters back
            nl = text.rfind("\n", 0, m.start())
            ls = 0 if nl < 0 else text.rfind("\n", 0, nl) + 1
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
    if _french_text(text):
        return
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
find_en_labelled_ids_r2.langs = ("en",)  # type: ignore[attr-defined]
find_en_labelled_ids_r2.canary = False  # type: ignore[attr-defined]  (round 2: the canary stays as in 0.4.4)
find_en_shaped_ids.langs = ("en",)  # type: ignore[attr-defined]

DETECTORS_EN_IDS = (find_en_labelled_ids, find_en_shaped_ids, find_en_labelled_ids_r2)
