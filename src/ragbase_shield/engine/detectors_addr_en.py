"""English address forms of the US postal standard that have no street (0.4.5 round 2, group "addr").

Registered from ``detectors.py`` (two lines at its end, added to ``DETECTORS_EN``). Each function carries
``langs = ("en",)`` and ``canary = False``, so a text read as French never runs it: the French output stays byte
for byte the same. Every rule comes from USPS Publication 28 (Postal Addressing Standards); the examples are
invented.

1. ``en_rural_route``: a rural route or highway contract route box (Publication 28, sections 24 and 25): "RR 3 Box
   18", "Rural Route 3, Box 18", "R.R. 2 Box 7A", "HC 68 Box 23", "Highway Contract Route 2 Box 9", "Star Route 1
   Box 4". The box number is required: "RR 3" or "Route 66" alone is no address. The town, state and ZIP that
   follow join the span (the shared US tail).
2. ``en_military``: an overseas military address (Publication 28, section 26): the last line "APO AE 09021",
   "FPO AP 96601", "DPO AA 34099" (a shape ordinary text does not have), with the line before it when it is a
   "PSC 1234, Box 5678", "CMR 450 Box 12", "Unit 2050 Box 4190" or a ship ("USS Example (DDG 99)").
3. ``en_grid``: a street grid address of the Utah and Idaho kind (Publication 28, section 233): "842 E 1700 S",
   "1250 West 300 North". It needs a tail (town, state, ZIP) or an address cue, because "100 North 200 East" could
   be a number in a table.
4. ``en_pr_area``: a Puerto Rico urbanization or condominium before its street on the same line (Publication 28,
   section 29): "URB Las Gladiolas 150 Calle A, San Juan, PR 00926", "COND Torre Alta 220 Calle Luna Apt 4".
"""
from __future__ import annotations

import re
from typing import Iterator

from . import detectors as det
from .detectors import PRIORITY, Candidate

__all__ = ["DETECTORS_ADDR_EN", "find_en_rural_route", "find_en_military", "find_en_grid", "find_en_pr_area"]

_SP = r"[  ]"
_CAPW = det._EN_CAPW

_RR_RE = re.compile(
    r"(?<![\w.])(?:R\.?" + _SP + r"?R\.?|RFD|R\.D\.|RD|HCR?|H\.C\.|"
    r"(?i:rural" + _SP + r"+(?:route|rte\.?)|highway" + _SP + r"+contract(?:" + _SP + r"+route)?|star" + _SP
    + r"+route|route|rte\.?))"
    r"" + _SP + r"{0,2}#?" + _SP + r"{0,2}\d{1,4},?" + _SP + r"{1,3}(?i:box)" + _SP + r"{1,3}#?\d{1,5}[A-Z]?(?![\w])"
)

_MIL_RE = re.compile(
    r"(?<![\w])(?:APO|FPO|DPO)" + _SP + r"{1,3}(?:AA|AE|AP)" + _SP + r"{1,3}\d{5}(?:-\d{4})?(?![\w\-])"
)
_MIL_HEAD_RE = re.compile(
    r"(?<![\w])(?:(?:PSC|CMR|UMR|OMC|Unit|UNIT)" + _SP + r"\d{1,5}(?:,?" + _SP + r"{1,3}(?i:box)" + _SP
    + r"{1,3}\d{1,5})?"
    r"|(?:USNS|USS|USCGC)" + _SP + r"{1,3}" + _CAPW + r"(?:" + _SP + r"{1,3}" + _CAPW + r"){0,3}(?:" + _SP
    + r"{1,3}\([A-Z]{1,4}[ \-]?\d{1,4}\))?)"
    r"(?:,[ \t ]{0,3}(?:\r?\n[ \t ]{0,8})?|[ \t ]{0,3}\r?\n[ \t ]{0,8}|" + _SP + r"{1,3})\Z"
)

_DIR = r"(?:North|South|East|West|NORTH|SOUTH|EAST|WEST|[NSEW]\.?)"
_GRID_RE = re.compile(
    r"(?<![\w\-/$#.,])\d{1,6}" + _SP + r"{1,2}" + _DIR + _SP + r"{1,2}\d{1,5}" + _SP + r"{1,2}" + _DIR + r"(?![\w])"
)

_PR_AREA_RE = re.compile(
    r"(?<![\w])(?:URB|Urb\.?|Urbanizaci[oó]n|URBANIZACI[OÓ]N|COND|Cond\.?|Condominio|CONDOMINIO)" + _SP + r"{1,3}"
    + _CAPW + r"(?:" + _SP + r"{1,3}(?:" + _CAPW + r"|de|del|la|las|los|el)){0,4}"
    r"(?:,[ \t ]{0,3}(?:\r?\n[ \t ]{0,8})?|[ \t ]{0,3}\r?\n[ \t ]{0,8}|" + _SP + r"{1,3})(?=\d)"
)

# A Puerto Rico street named by a number after its street word ("45 Calle 12", "8 Ave 3"; Publication 28 section 29)
_PR_NUM_STREET_RE = re.compile(
    r"\d{1,5}" + _SP + r"{1,3}(?:Calle|CALLE|Avenida|AVENIDA|Ave\.?|AVE)" + _SP + r"{1,3}\d{1,3}[A-Z]?(?![\w])"
)


def find_en_rural_route(text: str) -> Iterator[Candidate]:
    for m in _RR_RE.finditer(text):
        yield Candidate(m.start(), det._us_tail(text, m.end()), "ADDRESS", True, PRIORITY["ADDRESS"], "en_rural_route")


def find_en_military(text: str) -> Iterator[Candidate]:
    if "PO" not in text:
        return
    for m in _MIL_RE.finditer(text):
        start = m.start()
        h = _MIL_HEAD_RE.search(text, max(0, start - 80), start)
        if h:
            start = h.start()
        yield Candidate(start, m.end(), "ADDRESS", True, PRIORITY["ADDRESS"], "en_military")


def find_en_grid(text: str) -> Iterator[Candidate]:
    for m in _GRID_RE.finditer(text):
        end = det._us_tail(text, m.end())
        if end == m.end() and not det._en_addr_cue(text, m.start()):
            continue  # "100 North 200 East" alone: no town, no state, no cue
        yield Candidate(m.start(), end, "ADDRESS", True, PRIORITY["ADDRESS"], "en_grid")


def find_en_pr_area(text: str) -> Iterator[Candidate]:
    for m in _PR_AREA_RE.finditer(text):
        st = (det._US_ADDR_RE.match(text, m.end()) or det._EN_PREFIX_STREET_RE.match(text, m.end())
              or _PR_NUM_STREET_RE.match(text, m.end()))
        if st is None:
            continue
        yield Candidate(m.start(), det._us_tail(text, st.end()), "ADDRESS", True, PRIORITY["ADDRESS"], "en_pr_area")


DETECTORS_ADDR_EN = (find_en_rural_route, find_en_military, find_en_grid, find_en_pr_area)
for _f in DETECTORS_ADDR_EN:
    _f.langs = ("en",)  # type: ignore[attr-defined]
    _f.canary = False  # type: ignore[attr-defined]
