"""v0.4.5 round 2 repair (review "general_speed_diff", B2 and B3): no hang on a long chain of one unit.

B2: a chain of names joined by "&" is a list, not one company name of 2,000 words (a company name holds at most 4
links). B3: a run of one particle ("Mac Mac Mac") is no name, and the particle walk reads at most 3 particles. The
time limits are loose (the work was cubic and quadratic before: minutes, not seconds). Invented data only.
"""
from __future__ import annotations

import time

from ragbase_shield.engine import Masker, MemoryStore


def _mask(text: str, locale: str = "en"):
    m = Masker(MemoryStore(locale=locale), locale=locale, use_ner=False)
    t0 = time.perf_counter()
    res = m.mask(text)
    return res, time.perf_counter() - t0


def test_chain_of_2000_ampersand_links_ends_fast():
    text = "We act for Mr Ansgar Thistlewood in this matter. " + "Brock & " * 2000 + "\n"
    res, sec = _mask(text)
    assert sec < 6.0, sec
    assert "Thistlewood" not in res.text


def test_chain_of_and_links_and_mixed_lists_end_fast():
    for unit in ("Brock and ", "Brock & Co & ", "Hale, Brock & "):
        res, sec = _mask(unit * 1500 + "\n")
        assert sec < 6.0, (unit, sec)


def test_run_of_one_gaelic_particle_ends_fast_and_is_no_person():
    res, sec = _mask("Mac " * 25000 + "\n")
    assert sec < 8.0, sec
    assert not [s for s in res.spans if s.kind == "PERSON"]
    res, _ = _mask("Mac Mac\n")
    assert res.text == "Mac Mac\n"


def test_runs_of_other_particles_end_fast():
    for unit in ("Van ", "Ní ", "St. ", "de ", "Iolo ab "):
        res, sec = _mask(unit * 6000 + "\n")
        assert sec < 6.0, (unit, sec)


def test_real_names_with_particles_and_real_firms_are_still_masked():
    res, _ = _mask("Mr Fiachra Mac an tSionnaigh met Ms Odile van der Hoogenband. Brock, Hale & Thistlewood act "
                   "for the seller. Mr Cormac Mac Fhionnghaile signed.\n")
    out = res.text
    for name in ("Sionnaigh", "Hoogenband", "Thistlewood", "Fhionnghaile"):
        assert name not in out, out


def test_french_particles_are_unchanged():
    res, _ = _mask("Maître Yann de la Fontenelle représente M. Alain de de Kervoas.\n", "fr")
    assert "Fontenelle" not in res.text
