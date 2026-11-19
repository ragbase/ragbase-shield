"""English address forms of the US postal standard that have no street (0.4.5 round 2, group "addr").

Registered from ``detectors.py`` (a few lines at its end, added to ``DETECTORS_EN``). Each function carries
``langs = ("en",)`` and ``canary = False``, so a text read as French never runs it: the French output stays byte
for byte the same. Every rule comes from USPS Publication 28 (Postal Addressing Standards); the examples are
invented.

1. ``en_rural_route``: a rural route or highway contract route box (Publication 28, sections 24 and 25): "RR 3 Box
   18", "Rural Route 3, Box 18", "R.R. 2 Box 7A", "HC 68 Box 23", "Highway Contract Route 2 Box 9", "Star Route 1
   Box 4". The box number is required: "RR 3" or "Route 66" alone is no address; "Route 9, Box 14" and "RD 2 Box
   7" also need the town and state or an address cue. The town, state and ZIP that
   follow join the span (the shared US tail).
2. ``en_military``: an overseas military address (Publication 28, section 26): the last line "APO AE 09021",
   "FPO AP 96601", "DPO AA 34099" (a shape ordinary text does not have), with the line before it when it is a
   "PSC 1234, Box 5678", "CMR 450 Box 12", "Unit 2050 Box 4190" or a ship ("USS Example (DDG 99)").
3. ``en_grid``: a street grid address of the Utah and Idaho kind (Publication 28, section 233): "842 E 1700 S",
   "1250 West 300 North". It needs a tail (town, state, ZIP) or an address cue, because "100 North 200 East" could
   be a number in a table. With a cue only, the grid street needs 3 or more digits and the shape must not be map
   coordinates ("40 N 111 W").
4. ``en_pr_area``: a Puerto Rico urbanization or condominium before its street (Publication 28, section 29):
   "URB Las Gladiolas 150 Calle A, San Juan, PR 00926", "COND TORRE ALTA APT 4" then "220 AVE LUNA" and "PONCE
   PR 00698" on the next lines (the Publication 28 capital form).
5. ``en_highway``: a house number on a numbered highway or road (Publication 28, section 23): "1675 State Route
   18", "640 US Highway 12", "2385 FM 2920 Rd E", always with the town and the state.

Also here: the county names of the UK and Ireland (``EN_COUNTIES``) that end the chain of localities of
``detectors._en_town_chain``.
"""
from __future__ import annotations

import re
from typing import Iterator

from . import detectors as det
from .detectors import PRIORITY, Candidate

__all__ = ["DETECTORS_ADDR_EN", "find_en_rural_route", "find_en_military", "find_en_grid", "find_en_pr_area",
           "find_en_highway"]

_SP = r"[  ]"
_CAPW = det._EN_CAPW

# County names of the UK and Ireland, folded to lower case (round 2 repair, B1 of the review). After a street with
# no postcode, the chain of localities reads a 2nd or 3rd locality only when it is "Co. X" / "County X" or one of
# these names: so a statute or a defined term after the town ("..., Leeds, Housing Act") is never read as a place.
# Sources (public lists): the 48 ceremonial counties of England (ONS); the historic and former postal counties of
# Royal Mail addresses; the 22 principal areas and 8 preserved counties of Wales; the 32 council areas and the
# historic counties of Scotland; the 32 counties of the island of Ireland.
EN_COUNTIES = frozenset({
    # England: ceremonial counties (ONS)
    "bedfordshire", "berkshire", "bristol", "buckinghamshire", "cambridgeshire", "cheshire", "city of london",
    "cornwall", "cumbria", "derbyshire", "devon", "dorset", "durham", "county durham", "east riding of yorkshire",
    "east sussex", "essex", "gloucestershire", "greater london", "greater manchester", "hampshire", "herefordshire",
    "hertfordshire", "isle of wight", "kent", "lancashire", "leicestershire", "lincolnshire", "merseyside",
    "norfolk", "north yorkshire", "northamptonshire", "northumberland", "nottinghamshire", "oxfordshire", "rutland",
    "shropshire", "somerset", "south yorkshire", "staffordshire", "suffolk", "surrey", "tyne and wear",
    "warwickshire", "west midlands", "west sussex", "west yorkshire", "wiltshire", "worcestershire", "london",
    # England: historic and former postal counties still written in addresses, and their usual short forms
    "avon", "cleveland", "humberside", "north humberside", "south humberside", "middlesex", "sussex", "yorkshire",
    "cumberland", "westmorland", "huntingdonshire", "hants", "herts", "bucks", "berks", "beds", "oxon", "wilts",
    "glos", "lancs", "lincs", "leics", "notts", "northants", "staffs", "worcs", "warks", "salop",
    # Wales: principal areas and preserved counties
    "blaenau gwent", "bridgend", "caerphilly", "cardiff", "carmarthenshire", "ceredigion", "conwy", "denbighshire",
    "flintshire", "gwynedd", "isle of anglesey", "anglesey", "merthyr tydfil", "monmouthshire", "neath port talbot",
    "newport", "pembrokeshire", "powys", "rhondda cynon taf", "swansea", "torfaen", "vale of glamorgan", "wrexham",
    "clwyd", "dyfed", "gwent", "mid glamorgan", "south glamorgan", "west glamorgan", "glamorgan",
    # Scotland: council areas and historic counties
    "aberdeen", "aberdeen city", "aberdeenshire", "angus", "argyll and bute", "city of edinburgh", "edinburgh",
    "clackmannanshire", "dumfries and galloway", "dundee", "dundee city", "east ayrshire", "east dunbartonshire",
    "east lothian", "east renfrewshire", "falkirk", "fife", "glasgow", "glasgow city", "highland", "inverclyde",
    "midlothian", "moray", "na h-eileanan siar", "western isles", "north ayrshire", "north lanarkshire", "orkney",
    "orkney islands", "perth and kinross", "renfrewshire", "scottish borders", "shetland", "shetland islands",
    "south ayrshire", "south lanarkshire", "stirling", "west dunbartonshire", "west lothian", "argyll", "ayrshire",
    "banffshire", "berwickshire", "bute", "caithness", "dumfriesshire", "dunbartonshire", "inverness-shire",
    "kincardineshire", "kinross-shire", "kirkcudbrightshire", "lanarkshire", "nairnshire", "peeblesshire",
    "perthshire", "ross and cromarty", "ross-shire", "roxburghshire", "selkirkshire", "stirlingshire", "sutherland",
    "wigtownshire",
    # Ireland: the 32 counties (Republic of Ireland and Northern Ireland)
    "antrim", "armagh", "carlow", "cavan", "clare", "cork", "derry", "londonderry", "donegal", "down", "dublin",
    "fermanagh", "galway", "kerry", "kildare", "kilkenny", "laois", "leitrim", "limerick", "longford", "louth",
    "mayo", "meath", "monaghan", "offaly", "roscommon", "sligo", "tipperary", "tyrone", "waterford", "westmeath",
    "wexford", "wicklow",
})
# County names that are also first names or common words: without "Co." or "County" they count only at the end of
# a clause ("..., Ennis, Clare." but not "..., Leeds, Clare and I went")
EN_COUNTIES_AMBIGUOUS = frozenset({"clare", "kerry", "angus", "down", "durham", "stirling", "highland", "bute",
                                   "moray", "avon", "cleveland", "sutherland", "newport"})

# Rural route forms. "RR", "RFD", "Rural Route", "HC", "HCR", "Highway Contract" and "Star Route" name a rural
# delivery route and may stand alone. "Route", "Rte", "RD" and "R.D." are also ordinary words or abbreviations, so
# with them the box needs the US tail (town, state) or an address cue (round 2 repair, S2 of the review).
_RR_RE = re.compile(
    r"(?<![\w.])(?:(?P<strong>R\.?" + _SP + r"?R\.?|RFD|HCR?|H\.C\.|"
    r"(?i:rural" + _SP + r"+(?:route|rte\.?)|highway" + _SP + r"+contract(?:" + _SP + r"+route)?|star" + _SP
    + r"+route))|(?P<weak>R\.D\.|RD|(?i:route|rte\.?)))"
    r"" + _SP + r"{0,2}#?" + _SP + r"{0,2}\d{1,4},?" + _SP + r"{1,3}(?i:box)" + _SP + r"{1,3}#?\d{1,5}[A-Z]?(?![\w])"
)

_MIL_RE = re.compile(
    r"(?<![\w])(?:APO|FPO|DPO)" + _SP + r"{1,3}(?:AA|AE|AP)" + _SP + r"{1,3}\d{5}(?:-\d{4})?(?![\w\-])"
)
# A ship hull number: letters, an optional hyphen and more letters, then the number ("DDG 99", "T-AKE 14", "LHA-7")
_HULL = r"\([A-Z]{1,4}(?:-[A-Z]{1,4})?[ \-]?\d{1,4}\)"
_MIL_HEAD_RE = re.compile(
    r"(?<![\w])(?:(?:PSC|CMR|UMR|OMC|Unit|UNIT)" + _SP + r"\d{1,5}(?:,?" + _SP + r"{1,3}(?i:box)" + _SP
    + r"{1,3}\d{1,5})?"
    r"|(?:USNS|USS|USCGC)" + _SP + r"{1,3}" + _CAPW + r"(?:" + _SP + r"{1,3}" + _CAPW + r"){0,3}(?:" + _SP
    + r"{1,3}" + _HULL + r")?)"
    r"(?:,[ \t ]{0,3}(?:\r?\n[ \t ]{0,8})?|[ \t ]{0,3}\r?\n[ \t ]{0,8}|" + _SP + r"{1,3})\Z"
)

_DIR = r"(?:North|South|East|West|NORTH|SOUTH|EAST|WEST|[NSEW]\.?)"
_GRID_RE = re.compile(
    r"(?<![\w\-/$#.,])(?P<a>\d{1,6})" + _SP + r"{1,2}(?P<d1>" + _DIR + r")" + _SP + r"{1,2}(?P<b>\d{1,5})" + _SP
    + r"{1,2}(?P<d2>" + _DIR + r")(?![\w])"
)

# Puerto Rico (USPS Publication 28 section 29): an urbanization or a condominium name, an optional unit after a
# condominium name ("COND TORRE ALTA APT 1202"), then the street on the same line or on the next one.
_PR_UNIT = r"(?:APT|Apt\.?|STE|Ste\.?|UNIT|Unit|PH)" + _SP + r"{1,3}#?[A-Z\d][\w\-]{0,5}"
_PR_AREA_RE = re.compile(
    r"(?<![\w])(?:URB|Urb\.?|Urbanizaci[oó]n|URBANIZACI[OÓ]N|COND|Cond\.?|Condominio|CONDOMINIO)" + _SP + r"{1,3}"
    r"(?!" + _PR_UNIT + r")" + _CAPW + r"(?:" + _SP + r"{1,3}(?!" + _PR_UNIT + r")(?:" + _CAPW
    + r"|de|del|la|las|los|el)){0,4}"
    r"(?:,?" + _SP + r"{1,3}" + _PR_UNIT + r")?"
    r"(?:,[ \t ]{0,3}(?:\r?\n[ \t ]{0,8})?|[ \t ]{0,3}\r?\n[ \t ]{0,8}|" + _SP + r"{1,3})(?=\d)"
)
# A Puerto Rico street: the street word stands first, then a number or a name ("45 Calle 12", "3001 AVE ISLA
# VERDE", "8 Paseo Las Flores"; Publication 28 section 29 and appendix C1 Spanish street words)
_PR_STREET_RE = re.compile(
    r"\d{1,5}[A-Z]?" + _SP + r"{1,3}(?:Calle|CALLE|Avenida|AVENIDA|Ave\.?|AVE|Paseo|PASEO|Camino|CAMINO|Carr\.?|CARR)"
    r"(?:" + _SP + r"{1,3}\d{1,3}[A-Z]?|(?:" + _SP + r"{1,3}(?:" + _CAPW + r"|de|del|la|las|los|el|DE|DEL|LA|LAS|LOS"
    r"|EL)){1,4})(?![\w])"
)
# The last line of a Puerto Rico address in Publication 28 capitals: the town on the next line, then "PR" and the
# ZIP code, often with no comma ("\nSAN JUAN PR 00926")
_PR_TAIL_RE = re.compile(
    r"(?:,?" + _SP + r"{1,3}" + _PR_UNIT + r")?"
    r",?[ \t ]{0,3}(?:\r?\n[ \t ]{0,8})?[A-Z][\w'\-]*(?:" + _SP + r"[A-Z][\w'\-]*){0,3},?" + _SP
    + r"{1,3}(?:PR|Puerto" + _SP + r"Rico)" + _SP + r"{1,3}00[679]\d{2}(?:-\d{4})?(?![\w\-])"
)

# Highways and numbered roads after a house number (USPS Publication 28 section 23 and appendix C1): "1675 State
# Route 18", "640 US Highway 12", "35 County Road 112", "2385 FM 2920 Rd E", "77 Interstate 80 Business". A route
# number is no name, so the US tail (town and state) is required.
_HWY_RE = re.compile(
    r"(?<![\w\-/$#.,])(?P<num>\d{1,6}[A-Z]?)" + _SP + r"{1,2}"
    r"(?:(?:US|U\.S\.|State|STATE|County|COUNTY|Township|TOWNSHIP|Farm" + _SP + r"to" + _SP + r"Market|FM|Ranch"
    + _SP + r"to" + _SP + r"Market|Ranch|RANCH|RM|Interstate|INTERSTATE|IH|SR|CR|SH|TR)"
    r"(?:" + _SP + r"(?:Highway|HIGHWAY|Hwy|HWY|Route|ROUTE|Rte|RTE|Road|ROAD|Rd|RD)\.?)?"
    r"|(?:Highway|HIGHWAY|Hwy|HWY|Route|ROUTE|Rte|RTE)\.?)"
    r"" + _SP + r"{1,2}#?\d{1,4}[A-Z]?"
    r"(?:" + _SP + r"(?:Road|ROAD|Rd|RD|Highway|Hwy|HWY)\.?)?"
    r"(?:" + _SP + r"(?:North|South|East|West|NORTH|SOUTH|EAST|WEST|Bypass|BYP|Business|BUS|Spur|Loop|"
    r"N|S|E|W|NE|NW|SE|SW)\.?)?(?![\w])"
)
_STATE_END_RE = re.compile(
    r"(?:\d{5}(?:-\d{4})?|(?<![\w])[A-Z]{2}|" + "|".join(sorted(det._US_STATE_NAMES, key=len, reverse=True))
    + r")\Z"
)


def _tail_has_state(text: str, start: int, end: int) -> bool:
    """The text between ``start`` and ``end`` (a US tail) ends with a state or a ZIP code."""
    m = _STATE_END_RE.search(text, start, end)
    return bool(m) and (len(m.group()) != 2 or m.group() in det._US_STATE_ABBR)


def find_en_rural_route(text: str) -> Iterator[Candidate]:
    if "box" not in text.lower():
        return  # every form has a box number: most texts have no "box" at all (speed)
    for m in _RR_RE.finditer(text):
        end = det._us_tail(text, m.end())
        if m.group("weak") and end == m.end() and not det._en_addr_cue(text, m.start()):
            continue  # "Route 9, Box 14" in prose: no town, no state, no cue (S2)
        yield Candidate(m.start(), end, "ADDRESS", True, PRIORITY["ADDRESS"], "en_rural_route")


def find_en_military(text: str) -> Iterator[Candidate]:
    if "PO" not in text:
        return
    for m in _MIL_RE.finditer(text):
        start = m.start()
        h = _MIL_HEAD_RE.search(text, max(0, start - 80), start)
        if h:
            start = h.start()
        yield Candidate(start, m.end(), "ADDRESS", True, PRIORITY["ADDRESS"], "en_military")


def _coordinates(m: "re.Match[str]") -> bool:
    """"40 N 111 W": a latitude (up to 90, north or south) then a longitude (up to 180, east or west)."""
    d1, d2 = m.group("d1")[:1].upper(), m.group("d2")[:1].upper()
    return d1 in "NS" and d2 in "EW" and int(m.group("a")) <= 90 and int(m.group("b")) <= 180


def find_en_grid(text: str) -> Iterator[Candidate]:
    for m in _GRID_RE.finditer(text):
        end = det._us_tail(text, m.end())
        if end == m.end():
            # no town and no state: only after an address cue, with a grid street of 3 or more digits, and never
            # in the shape of map coordinates (S3 of the review: "located at 40 N 111 W according to the survey")
            if not det._en_addr_cue(text, m.start()) or len(m.group("b")) < 3 or _coordinates(m):
                continue
        yield Candidate(m.start(), end, "ADDRESS", True, PRIORITY["ADDRESS"], "en_grid")


def find_en_pr_area(text: str) -> Iterator[Candidate]:
    if not any(w in text for w in ("URB", "Urb", "COND", "Cond")):
        return  # speed: the area word must be there
    for m in _PR_AREA_RE.finditer(text):
        st = (_PR_STREET_RE.match(text, m.end()) or det._US_ADDR_RE.match(text, m.end())
              or det._EN_PREFIX_STREET_RE.match(text, m.end()))
        if st is None:
            continue
        t = _PR_TAIL_RE.match(text, st.end())
        end = t.end() if t else det._us_tail(text, st.end())
        yield Candidate(m.start(), end, "ADDRESS", True, PRIORITY["ADDRESS"], "en_pr_area")


def find_en_highway(text: str) -> Iterator[Candidate]:
    for m in _HWY_RE.finditer(text):
        end = det._us_tail(text, m.end())
        if end == m.end() or not _tail_has_state(text, m.end(), end):
            continue  # "the 12 County Road 44 projects": a route number with no town and state is no address
        s = det._en_parts_back(text, m.start(), head=True)
        yield Candidate(m.start() if s is None else s, end, "ADDRESS", True, PRIORITY["ADDRESS"], "en_highway")


DETECTORS_ADDR_EN = (find_en_rural_route, find_en_military, find_en_grid, find_en_pr_area, find_en_highway)
for _f in DETECTORS_ADDR_EN:
    _f.langs = ("en",)  # type: ignore[attr-defined]
    _f.canary = False  # type: ignore[attr-defined]
