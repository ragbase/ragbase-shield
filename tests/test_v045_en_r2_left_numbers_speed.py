"""0.4.5 round 2 close-out (numbers, references, addresses, speed), point M9 and the speed rule B4.

1. The French pattern "town (postcode)" read a hyphen both as a part of a word and as a link between two words, so
   a run of "A1-A1-A1-..." took minutes (also in 0.4.4). ``_city_postcode_spans`` gives the same matches in
   linear time: the two are compared here on thousands of small invented strings.
2. One "word" of thousands of letters, digits and hyphens made the English court, county, statute and "City, ST
   ZIP" scans quadratic. They read a copy with such runs blanked out.
3. Short values are folded once per mask call; the cache is empty after the call (no client text is kept).
4. The table rows of a text are read once per ``detect_candidates`` call; nothing is kept after the call.
All text is invented.
"""
from __future__ import annotations

import random
import time

import pytest

from ragbase_shield.engine import Masker, MemoryStore
from ragbase_shield.engine import detectors as det
from ragbase_shield.engine import normalize as nz_mod  # noqa: F401  (the package exports a function of that name)
from ragbase_shield.engine.normalize import _fold_value_cached, fold, phrase_tokens, tokens
from ragbase_shield.engine.normalize import normalize as normalize_value


def _mask(text: str, lang: str = "en"):
    return Masker(MemoryStore(locale=lang), locale=lang, use_ner=False).mask(text)


_ATOMS = ["Nantes", "Saint", "Brive", "A", "Ab", "de", "la", "le", "les", "des", "du", "sur", "sous", "en", "aux",
          "d'", "d’", "x", "bar", "-", "-", " ", " ", " ", "  ", "\n", "(44000)", "( 19100 )", "(99999)", "(4400)",
          "'", ",", "É", "1", "_", "à"]


def test_fast_town_postcode_pattern_gives_the_same_matches():
    r = random.Random(4471)
    seen = 0
    for _ in range(30000):
        t = "".join(r.choice(_ATOMS) for _ in range(r.randint(1, 14)))
        old = [(m.start(), m.end()) for m in det._CITY_POSTCODE_RE.finditer(t)]
        seen += bool(old)
        assert list(det._city_postcode_spans(t)) == old, t
    assert seen > 500  # the comparison is not empty


@pytest.mark.parametrize("text, town", [
    ("Demeurant à Brive-la-Gaillarde (19100), il conteste.", "Brive-la-Gaillarde (19100)"),
    ("dont le siège est à Saint-Jean de-la-Tour (44000)", "Saint-Jean de-la-Tour (44000)"),
    ("Le siège est à Villers sur-Mer Plage Nord Est Sud (14640).", "Villers sur-Mer Plage Nord Est Sud (14640)"),
])
def test_town_postcode_examples(text, town):
    old = [text[m.start():m.end()] for m in det._CITY_POSTCODE_RE.finditer(text)]
    new = [text[s:e] for s, e in det._city_postcode_spans(text)]
    assert new == old
    assert town.split(" (")[1] in "".join(new)


def test_french_town_and_postcode_is_still_masked():
    out = _mask("Madame Clémence Morvandiau, demeurant à Brive-la-Gaillarde (19100), conteste.", lang="fr").text
    assert "19100" not in out


@pytest.mark.parametrize("unit", ["A1-", "Ab-", "A-", "-A", "A'", "Ab-Cd-"])
def test_one_giant_word_stays_linear(unit):
    lang = "en"
    _mask("Warm up with Mr Osric Pellingham of 1 Tanner Row, Leeds LS1 1AA.")
    t0 = time.process_time()
    res = _mask(unit * 20000, lang)
    assert time.process_time() - t0 < 12.0  # 0.4.4 and round 1 need minutes; this needs about 1 second
    assert res.text == unit * 20000


def test_giant_word_in_french_text_stays_linear():
    t0 = time.process_time()
    _mask("Bonjour Madame, voici le texte : " + "A1-" * 20000, "fr")
    assert time.process_time() - t0 < 12.0


def test_blanking_keeps_ordinary_text_and_offsets():
    text = "The Brent Council met at the County Court at Leeds under the Housing Act 1988."
    assert det.blank_long_runs(text) is text
    long = "See " + "Q9-" * 80 + " and the Housing Act 1988."
    blank = det.blank_long_runs(long)
    assert len(blank) == len(long) and blank.endswith(" and the Housing Act 1988.") and "Q9-" not in blank


def test_law_after_a_giant_word_stays_readable_and_a_name_is_masked():
    text = "Token " + "Zq7-" * 100 + " was sent. Under the Housing Act 1988, Mr Barnaby Wendlow must reply."
    out = _mask(text).text
    assert "Housing Act 1988" in out and "Wendlow" not in out


@pytest.mark.parametrize("value", ["Élodie  D’Arcy-Smith", "  O'Brien & Co.  ", "STRASSE-ß 12", "a b\tc", "", "x" * 300])
def test_short_value_folding_is_the_same_as_the_full_fold(value):
    assert normalize_value(value) == fold(value).text.strip()
    assert phrase_tokens(value) == tuple(t for t, _, _ in tokens(fold(value).text))
    assert phrase_tokens(value, confusables=True) == tuple(t for t, _, _ in tokens(fold(value, confusables=True).text))


def test_value_cache_is_empty_after_a_mask_call():
    _mask("Ms Henrietta Thrushwell of Dunmarrow Ltd wrote to Mr Osric Pellingham on 4 May.")
    assert _fold_value_cached.cache_info().currsize == 0
    assert det._TABLE_ROWS_MEMO[0] is None


def test_table_rows_are_the_same_with_and_without_the_call_memo():
    text = "Payee | Account | Ref\nOsric Pellingham | 40418822 | QX-7741\nHenrietta Thrushwell | 77120045 | QX-7742\n"
    alone = det._table_rows(text)
    cands = det.detect_candidates(text, lang="en")
    assert det._TABLE_ROWS_MEMO[0] is None
    assert alone == det._table_rows_read(text) and len(alone) == 2
    assert any(text[c.start:c.end] == "40418822" for c in cands)
