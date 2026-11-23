"""0.4.5 round 2 close-out (numbers, references, addresses), point M8.

1. A US town whose first word is written short ("St. Augustine", "Mt. Pleasant", "Ft. Collins", "Pt. Reyes
   Station") is part of the address: before, the span stopped at "St" and the town got a second code.
2. A county that is also a first name or a common word (Clare, Kerry, Angus, Down) after the street AND the town of
   an address joins the address also before a comma; before a word ("..., Leeds, Clare and I went") it does not.
3. A town that is also a first name stays in the address ("..., Austin, TX 78701").
All addresses are invented.
"""
from __future__ import annotations

import pytest

from ragbase_shield.engine import Masker, MemoryStore


def _spans(text: str, lang: str = "en"):
    res = Masker(MemoryStore(locale=lang), locale=lang, use_ner=False).mask(text)
    return [(s.kind, text[s.start:s.end]) for s in res.spans]


@pytest.mark.parametrize("text, address", [
    ("She resides at 418 Larkspur Avenue, St. Augustine, FL 32084.", "418 Larkspur Avenue, St. Augustine, FL 32084"),
    ("Mail to 77 Ridgeback Road, Mt. Pleasant, SC 29464, by Friday.", "77 Ridgeback Road, Mt. Pleasant, SC 29464"),
    ("The property at 1900 Canal Street, Ft. Lauderdale, FL 33301 was sold.", "1900 Canal Street, Ft. Lauderdale, FL 33301"),
    ("9 Shoreline Drive, Pt. Reyes Station, CA 94956", "9 Shoreline Drive, Pt. Reyes Station, CA 94956"),
    ("The office moved to Ft. Collins, CO 80521 last year.", "Ft. Collins, CO 80521"),
    ("He lives at 250 Orchard Lane, Austin, TX 78701 with his wife.", "250 Orchard Lane, Austin, TX 78701"),
    ("Send it to 61 Millrace Road, Florence, AL 35630.", "61 Millrace Road, Florence, AL 35630"),
])
def test_us_town_is_inside_the_one_address_span(text, address):
    assert _spans(text) == [("ADDRESS", address)]


@pytest.mark.parametrize("text, address", [
    ("12 Quay Street, Ennis, Clare, and the lands beyond were sold.", "12 Quay Street, Ennis, Clare"),
    ("of 4 Castle Wynd, Forfar, Angus, Trinity Term 2024.", "4 Castle Wynd, Forfar, Angus"),
    ("8 Strand Road, Tralee, Kerry, where the will was signed.", "8 Strand Road, Tralee, Kerry"),
    ("3 Mill Lane, Banbridge, Down, being the registered office.", "3 Mill Lane, Banbridge, Down"),
])
def test_ambiguous_county_after_street_and_town_joins_before_a_comma(text, address):
    assert _spans(text)[0] == ("ADDRESS", address)


def test_ambiguous_county_word_before_a_word_is_not_the_county():
    spans = _spans("We met at 3 Mill Lane, Leeds, Clare and I went home.")
    assert ("ADDRESS", "3 Mill Lane, Leeds") in spans
    assert not any(k == "ADDRESS" and "Clare" in v for k, v in spans)


def test_street_type_st_before_a_sentence_is_not_a_town_prefix():
    spans = _spans("She saw him at 14 Oakfield St. Louis was there too.")
    assert spans[0] == ("ADDRESS", "14 Oakfield St.")
    assert _spans("Send to 14 Oakfield St. Springfield, IL 62704 today.") == [("ADDRESS", "14 Oakfield St. Springfield, IL 62704")]


def test_french_address_is_not_changed_by_the_short_town_word():
    text = "Il habite 12 rue des Glycines, 59300 Valenciennes, près de St. Amand."
    spans = _spans(text, "fr")
    assert ("ADDRESS", "12 rue des Glycines, 59300 Valenciennes") in spans


def test_half_a_numbered_route_is_never_masked():
    assert _spans("The 12 County Road 44 projects were delayed.") == []
    assert _spans("The 3 State Road 9 upgrades and the 40 US Highway 12 works are late.") == []
    whole = _spans("She lives at 35 County Road 112, Fort Payne, AL 35967.")
    assert whole == [("ADDRESS", "35 County Road 112, Fort Payne, AL 35967")]
    assert _spans("He lives at 12 Orchard Road, Fort Payne, AL 35967.") == [("ADDRESS", "12 Orchard Road, Fort Payne, AL 35967")]
