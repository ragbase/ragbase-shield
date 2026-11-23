"""0.4.5 round 2 close-out (persons and organisations), point N11: a named site written with its type word and its
head noun ("Kilbride Technology Campus", "Halsey Retail Park", "Thackley Industrial Estate") is masked whole, never in
part. The company suffix rule stopped at the type word ("Technology", "Retail", "Industrial", "Trading") and left the
head noun readable ("COMPANY_A Campus"); 0.4.4 masked "<Name> Retail Park" whole. The head nouns are the Ordnance
Survey Open Names local types of business and industrial sites (Park, Estate, Campus, Centre). A head noun that
starts a street name ("... Park Lane") is not taken. Invented names only.
"""
from __future__ import annotations

import pytest

from ragbase_shield.engine import Masker, MemoryStore


def _mask(text: str, lang: str = "en") -> str:
    return Masker(MemoryStore(locale=lang), locale=lang, use_ner=False).mask(text).text


@pytest.mark.parametrize("text, head", [
    ("The office is on the Kilbride Technology Campus.", "Campus"),
    ("Thackley Industrial Estate floods each year.", "Estate"),
    ("The store at Halsey Retail Park closed.", "Park"),
    ("Corrow Trading Estate is sold.", "Estate"),
    ("Deliveries go to the Quenby Logistics Centre on Monday.", "Centre"),
])
def test_named_site_is_masked_whole(text, head):
    out = _mask(text)
    assert head not in out, out


def test_site_head_word_that_starts_a_street_is_not_taken():
    out = _mask("Thornquill Trading moved to 4 Park Lane, Leeds.")
    assert "Park Lane" in out or "ADDRESS" in out, out


def test_plain_site_words_stay_readable():
    out = _mask("The business park and the industrial estate are near the retail park.")
    assert out == "The business park and the industrial estate are near the retail park."


def test_french_site_is_not_read_by_this_rule():
    out = _mask("La société Kilbride Technologie occupe le parc d'activités.", lang="fr")
    assert "parc d'activités" in out
