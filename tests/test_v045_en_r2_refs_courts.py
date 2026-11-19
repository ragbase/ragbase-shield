"""0.4.5 round 2 (refs, L5): US county courts, caption lines and rules of procedure stay readable; the last
canary of the service leaves a value word alone inside them. Invented names only.

Sources: the names of US state trial courts ("Circuit Court of the <n> Judicial Circuit in and for <X> County",
"County Court in and for <X> County", "District Court of <X> County, <State>"), pleading captions, The Bluebook
rule 12.9.3 (rules of procedure and evidence).
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from ragbase_shield.engine import Masker, MemoryStore
from ragbase_shield.engine import locale as lc
from ragbase_shield.engine.normalize import fold, tokens
from ragbase_shield.service import _outside_english_law


def protected(text: str) -> list[str]:
    f = fold(text)
    iv = lc.protected_intervals_en(text, f, tokens(f.text))
    return [text[s:e] for s, e in zip(iv._starts, iv._ends)]


def masked(text: str, lang: str = "en") -> str:
    return Masker(MemoryStore(locale=lang), locale=lang, language=lang, use_ner=False).mask(text).text


@pytest.mark.parametrize("text, kept", [
    ("Venue lies in the Circuit Court of the Sixth Judicial Circuit in and for Pinellas County, Florida, as agreed.",
     "Pinellas County, Florida"),
    ("IN THE DISTRICT COURT OF\nOSPREY BLUFF COUNTY, TEXAS\n512TH JUDICIAL DISTRICT", "OSPREY BLUFF COUNTY, TEXAS"),
    ("Filed in the Superior Court of California, San Luis Obispo County, on 4 May.", "San Luis Obispo County"),
    ("Recorded in East Baton Rouge Parish, Louisiana, on 2 June.", "East Baton Rouge Parish, Louisiana"),
])
def test_county_and_state_are_protected(text, kept):
    assert any(kept in p for p in protected(text)), protected(text)


@pytest.mark.parametrize("rule", [
    "Texas Rule of Civil Procedure 166",
    "Florida Rule of Judicial Administration 2.520",
    "Federal Rules of Evidence 803(6)",
    "Fed. R. Civ. P. 26(b)(1)",
    "Tex. R. Civ. P. 194.2",
    "Fla. R. Civ. P. 1.442",
    "Fed. R. Evid. 702",
])
def test_rule_by_number_stays_readable(rule):
    text = "Discovery proceeds under " + rule + ", as Wendell Ashcroft requests."
    out = masked(text)
    assert rule in out and "Ashcroft" not in out


def test_company_named_after_a_county_is_not_protected_by_the_county_rule():
    text = "Her carrier is Bayou Ridge Fen County Mutual Insurance Company."
    assert not any("Bayou Ridge Fen County Mutual" in p for p in protected(text))


def _hit(text, word):
    s = text.index(word)
    return SimpleNamespace(start=s, end=s + len(word), kind="ORG", value=word)


def test_canary_keeps_a_value_word_inside_a_county_court():
    text = ("Venue lies exclusively in the Circuit Court of the Sixth Judicial Circuit in and for Pinellas County, "
            "Florida. Pinellas Bay will deliver the goods to the buyer.")
    first = _hit(text, "Pinellas")
    second = SimpleNamespace(start=text.rindex("Pinellas"), end=text.rindex("Pinellas") + 8, kind="ORG",
                             value="Pinellas")
    left = _outside_english_law(text, [first, second], SimpleNamespace(locale="en"))
    assert left == [second]


def test_canary_unchanged_for_a_french_dossier_or_text():
    text = "Le tribunal judiciaire de Lyon a statué sur la demande de la société Pinellas County SAS le 3 mai."
    hit = _hit(text, "Pinellas")
    assert _outside_english_law(text, [hit], SimpleNamespace(locale="fr")) == [hit]
    assert _outside_english_law(text, [hit], SimpleNamespace(locale="en")) == [hit]  # the text reads as French
    assert _outside_english_law(text, [hit], None) == [hit]


def test_french_county_words_are_not_touched():
    out = masked("Mme Odile Ferrand demeure à Orange County, selon le courrier du 3 mai 2024 adressé au tribunal.",
                 lang="fr")
    assert "Ferrand" not in out
