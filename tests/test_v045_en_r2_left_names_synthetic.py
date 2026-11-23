"""0.4.5, close-out of round 2 (persons and organisations), point N14: the random failure of
tests/test_v03_synthetic.py::test_masker_real_name_equal_to_an_earlier_fake_is_still_masked.

Real cause: the English pool of fake given names (lexicon/synthetic_first_en.txt) held two given names that no English
first-name list held ("Felicity", "Barnaby"). "Felicity" is also a word of the English vocabulary list, so the rules
saw "Mr. Felicity Kestrelford" as a title before an ordinary word and masked nothing: when the draw gave "Felicity",
the real name equal to the earlier fake stayed readable. The French pool already holds only French first names.
Fix: both names are in the [supplement] section of lexicon/en_first_names.txt, and every given name of a fake pool
must be a known first name of its locale (guard below). All texts are invented."""
from __future__ import annotations

from importlib import resources

import pytest

from ragbase_shield.engine import Masker, MemoryStore
from ragbase_shield.engine import locale as lc
from ragbase_shield.engine.normalize import fold_word


def _pool(name: str) -> list[str]:
    data = resources.files("ragbase_shield.engine.lexicon").joinpath(name).read_text(encoding="utf-8")
    return [ln.split("\t")[0].strip() for ln in data.splitlines() if ln.strip() and not ln.startswith("#")]


def _mask(text: str, locale: str = "en") -> str:
    return Masker(MemoryStore(locale=locale), locale=locale, use_ner=False).mask(text).text


@pytest.mark.parametrize("locale, pool", [("en", "synthetic_first_en.txt"), ("fr", "synthetic_first_fr.txt")])
def test_every_fake_given_name_is_a_known_first_name_of_its_locale(locale, pool):
    b = lc.bundle(locale)
    unknown = [n for n in _pool(pool) if fold_word(n) not in b.all_first_names]
    assert unknown == []


def test_a_real_name_made_of_any_fake_english_given_name_is_masked():
    # the test of v0.3 draws ONE of these names at random; here every name of the pool is tried
    left = []
    for given in _pool("synthetic_first_en.txt"):
        out = _mask(f"Mr. {given} Kestrelford joined the call.")
        if "Kestrelford" in out or given in out:
            left.append(given)
    assert left == []


@pytest.mark.parametrize("text, name", [
    ("Ms Felicity Ardwhistle signed the tenancy on 4 May 2026.", "Felicity"),
    ("Witness: Felicity Ardwhistle", "Felicity"),
    ("Barnaby Quennock is the second defendant.", "Barnaby"),
    ("Mr Barnaby Quennock was served on 2 June 2026.", "Barnaby"),
])
def test_the_two_given_names_are_masked_in_ordinary_english(text, name):
    out = _mask(text)
    assert name not in out, out


@pytest.mark.parametrize("text", [
    "The clause was drafted with some felicity and the court said so.",
    "The judge praised the felicity of the drafting.",
])
def test_the_ordinary_word_in_lower_case_stays_readable(text):
    assert _mask(text) == text


def test_french_text_is_unchanged():
    text = "Le juge a salué la félicité de la rédaction du bail du 4 mai 2026."
    assert _mask(text, "fr") == text
