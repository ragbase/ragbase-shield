"""v0.4.5 round 2 repair (reviews "general_speed_diff" S3, "leaks" S6 and S7): more identifier cues, each with the
value shape of the body that issues the number (USCIS, CMS, GLEIF ISO 17442, HMPPS, NHS, HMRC, the FCA Mutuals
Register, Pay.UK), handles after a platform cue with a colon, and letter references with "Mc" or "O'" initials.
Invented data only.
"""
from __future__ import annotations

import pytest

from ragbase_shield.engine import Masker, MemoryStore


def _mask(text: str, locale: str = "en") -> str:
    return Masker(MemoryStore(locale=locale), locale=locale, use_ner=False).mask(text).text


@pytest.mark.parametrize("text, value", [
    ("Student ID: 60583771\n", "60583771"),
    ("Student number 60583771 is on the letter.\n", "60583771"),
    ("Prison number: K7031QV\n", "K7031QV"),
    ("A-Number: A208 613 905\n", "208 613 905"),
    ("Alien Registration Number: A208613905\n", "208613905"),
    ("USCIS receipt number: WAC2290061385\n", "WAC2290061385"),
    ("Council tax account: 8155231006\n", "8155231006"),
    ("Hospital number: H7031826\n", "H7031826"),
    ("NHS number: 943 476 5919\n", "943 476 5919"),
    ("Medicare number: 4KV7-TM5-XR28\n", "4KV7-TM5-XR28"),
    ("LEI: 8156007QWHVTLD9K3R47\n", "8156007QWHVTLD9K3R47"),
    ("D-U-N-S number: 27-061-4935\n", "27-061-4935"),
    ("SSN ending in 7306\n", "7306"),
    ("The last four digits of his SSN are 7306.\n", "7306"),
    ("UTRN 703915826MC\n", "703915826MC"),
    ("The society is registered under number IP70318R.\n", "IP70318R"),
    ("Please pay to account 6613350072 at the bank.\n", "6613350072"),
    ("I paid my notice into 30-61-27 70391582 last week.\n", "30-61-27 70391582"),
    ("Bank details: 30-61-27 / 70391582\n", "70391582"),
    ("Title numbers WK703915 (leasehold) and WK12044 (freehold) are charged.\n", "WK12044"),
    ("Our ref: FMcA/rg/70391\n", "FMcA/rg/70391"),
    ("Ref: O'B/70391/kt\n", "O'B/70391/kt"),
    ("Our ref: DMcK.7039.26\n", "DMcK.7039.26"),
    ("Skype: odile.hartsell47\n", "odile.hartsell47"),
    ("Instagram: odile.h.447\n", "odile.h.447"),
    ("Her user name on the portal is ohartsell47.\n", "ohartsell47"),
])
def test_value_after_a_public_cue_is_masked_whole(text, value):
    out = _mask(text)
    assert value not in out, out
    for part in value.replace("/", " ").replace("-", " ").replace(".", " ").split():
        if len(part) >= 4:
            assert part not in out, (part, out)


def test_the_label_lei_is_a_label_not_a_person():
    out = _mask("LEI: 8156007QWHVTLD9K3R47\n")
    assert out.startswith("LEI: ") and "PERSON" not in out


@pytest.mark.parametrize("text", [
    "Student numbers rose in 2024-25 and the student 2026 intake is full.\n",
    "The prison number of places fell. The hospital number one priority is safety.\n",
    "Skype: tomorrow at ten. Telegram: yes please.\n",
    "Her login on the site is still locked. The user name field is empty.\n",
    "The receipt number of items was 12.\n",
    "The account manager called. An account of 2026 events follows.\n",
    "The score was 20-44-18 in the three rounds.\n",
    "Title numbers are listed (see below) and 2026 is the year.\n",
])
def test_ordinary_text_with_the_cue_words_is_unchanged(text):
    assert _mask(text) == text


def test_french_text_with_these_cues_is_unchanged_by_the_new_rules():
    text = "Skype : demain à dix heures. Le compte 6613350072 est ouvert. LEI : voir ci-dessous.\n"
    a = _mask(text, "fr")
    assert "Skype : demain" in a and "LEI : voir" in a
