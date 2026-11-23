"""0.4.5 round 2, group "robust": the word lists of the cross-dossier canary and of the first names (D9, N3, S4).

Every value here is a public word or a public frequent surname; no value comes from a test set."""
from __future__ import annotations

import gzip
import importlib.util
from pathlib import Path

from ragbase_shield.engine import en_cross_guard as cg
from ragbase_shield.engine import lexicon as lx
from ragbase_shield.engine import locale as lc

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "bench" / "tools"


def _surnames() -> set[str]:
    return {ln.strip() for ln in (TOOLS / "en_frequent_surnames.txt").read_text(encoding="utf-8").splitlines()
            if ln.strip() and not ln.startswith("#")}


def _broad() -> set[str]:
    return {ln.split("\t")[0].strip() for ln in lx.read_sections("en_first_names.txt").get("broad", [])}


def test_no_frequent_surname_stays_in_the_broad_first_names():
    assert not _surnames() & _broad()


def test_the_build_script_drops_frequent_surnames_and_hashed_names():
    spec = importlib.util.spec_from_file_location("bfn", TOOLS / "build_en_first_names_broad.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert "sullivan" in mod.frequent_surnames()
    h = mod.name_hash("zorblatt")
    assert mod.dropped("zorblatt", set(), {h})
    assert mod.dropped("webb", mod.frequent_surnames(), set())
    assert not mod.dropped("sorcha", mod.frequent_surnames(), set())


def test_dictionary_is_sorted_and_holds_no_first_name_or_frequent_surname():
    raw = (Path(lx.__file__).parent / "en_dictionary.txt.gz").read_bytes()
    words = gzip.decompress(raw).decode("ascii").split("\n")[:-1]
    assert words == sorted(set(words))
    assert all(len(w) >= 4 and w.isalpha() and w.islower() for w in words)
    ws = set(words)
    assert not ws & _surnames()
    assert not ws & set(lc.bundle("en").all_first_names) - {"will"}


def test_dictionary_word_reads_ordinary_words_and_regular_endings():
    for w in ("base", "premium", "practice", "seasonal", "partnerships", "ledger", "quorum", "retainer",
              "escrow", "closing", "harbour", "organisation", "centre", "analysed", "accruals"):
        assert cg.dictionary_word(w), w
    for w in ("quarrington", "pellingham", "okonedo", "brakevald", "sullivan", "webb", "sorcha", "zz", "a1b2"):
        assert not cg.dictionary_word(w), w


def test_binary_search_finds_every_word_and_nothing_else():
    raw = (Path(lx.__file__).parent / "en_dictionary.txt.gz").read_bytes()
    words = gzip.decompress(raw).decode("ascii").split("\n")[:-1]
    for w in words[::97] + [words[0], words[-1]]:
        assert cg._in_blob(w)
    for w in ("aaaa0", "zzzzzzzzz", "", "élan", words[0][:-1] + "~"):
        assert not cg._in_blob(w)
