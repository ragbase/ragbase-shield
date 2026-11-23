"""v0.4.5 round 2 repair (review "general_speed_diff", S5): ``Masker.scan`` (the last check of an answer) keeps no
client text in the speed caches, as ``Masker.mask`` already does. Invented data only.
"""
from __future__ import annotations

import importlib

from ragbase_shield.engine import Masker, MemoryStore
from ragbase_shield.engine import detectors as det
from ragbase_shield.engine import detectors_en_ids as dei
from ragbase_shield.engine import en_cross_guard as cg
from ragbase_shield.engine import en_orgs
from ragbase_shield.engine import en_people as enp
from ragbase_shield.engine import en_people_r2 as enr2
from ragbase_shield.engine import locale as lc
from ragbase_shield.engine import masker as mk

nz = importlib.import_module("ragbase_shield.engine.normalize")

TEXT = ("Dear Ms Hartsell,\nWe act for Ansgar Thistlewood of 14 Kiln Street, York YO1 7HH. zelda rang about the "
        "brackenhurst file. \"Walt\" means Walter Thistlewood. Fee earner: AT\nOur ref: AT/kls/60583\n"
        "Yours sincerely,\nOttilie Brackenthwaite\n")


def _held() -> dict:
    d = {
        "casual": mk._casual_text.cache_info().currsize,
        "us_addr": det._us_addr_matches.cache_info().currsize,
        "scores": lc._LAST_SCORES[0] is not None,
        "french": dei._LAST_FRENCH[0] is not None,
        "lines": mk._LINE_MEMO[0] is not None,
        "parse": enp._parse.cache_info().currsize,
        "fold": nz._fold_value_cached.cache_info().currsize,
        "given": enr2._given_like_en.cache_info().currsize,
        "dictionary": cg.dictionary_word.cache_info().currsize,
        "terms": en_orgs._LAST_TERMS[0] is not None,
        "zones": enp._LAST_ZONES[0] is not None,
    }
    return {k: v for k, v in d.items() if v}


def test_mask_keeps_no_text_in_the_caches():
    m = Masker(MemoryStore(locale="en"), locale="en", use_ner=False)
    m.mask(TEXT)
    assert _held() == {}


def test_scan_keeps_no_text_in_the_caches():
    m = Masker(MemoryStore(locale="en"), locale="en", use_ner=False)
    m.mask(TEXT)
    spans = m.scan(TEXT)
    assert spans, "the canary finds the known values"
    assert _held() == {}


def test_scan_of_a_french_text_keeps_no_text_and_finds_the_same_spans():
    fr = "Madame Clémence Morvandiau, demeurant 14 rue des Glycines, 59300 Valenciennes, a saisi le conseil.\n"
    m = Masker(MemoryStore(locale="fr"), locale="fr", use_ner=False)
    m.mask(fr)
    a = [(s.start, s.end, s.kind) for s in m.scan(fr)]
    b = [(s.start, s.end, s.kind) for s in m.scan(fr)]
    assert a == b and a
    assert _held() == {}
