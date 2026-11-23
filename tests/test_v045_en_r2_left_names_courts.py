"""0.4.5 round 2 close-out (persons and organisations), point N4: a court list, a division or a chamber is never read
as a company or a person.

- "Insolvency and Companies List" (and the "Insolvency and Companies Court Judge" of the Business and Property
  Courts) was read as the firm "Insolvency and Companies" by the firm rule "<Name> and Company": a court head word
  after "and Companies" now ends that rule.
- "First-tier Tribunal (General Regulatory Chamber)" was read as the title "General" and the person "Regulatory
  Chamber": after a title adjective (General, Major, Master...), ordinary words that end with the head word of a
  court, a chamber or a public body are a body, not a person ("General Medical Council").
Real people after a military title and real firms named "<Name> and Company" are kept. Invented names only.
"""
from __future__ import annotations

import pytest

from ragbase_shield.engine import Masker, MemoryStore


def _mask(text: str, lang: str = "en") -> str:
    return Masker(MemoryStore(locale=lang), locale=lang, use_ner=False).mask(text).text


@pytest.mark.parametrize("text, kept", [
    ("The claim is in the Insolvency and Companies List of the High Court.", "Insolvency and Companies List"),
    ("Before Insolvency and Companies Court Judge Pellowby.", "Insolvency and Companies Court Judge"),
    ("Appeal to the First-tier Tribunal (General Regulatory Chamber) was lodged.", "General Regulatory Chamber"),
    ("The General Medical Council opened an inquiry.", "General Medical Council"),
    ("A note from the Major Crimes Division arrived.", "Major Crimes Division"),
])
def test_court_lists_chambers_and_bodies_stay_readable(text, kept):
    out = _mask(text)
    assert kept in out, out


def test_real_people_after_a_military_title_and_real_firms_are_kept():
    out = _mask("General Brackenthwaite-Basset retired. Major Tavistock-Rhee wrote. Pellowby and Company LLP replied.")
    assert "Brackenthwaite-Basset" not in out and "Tavistock-Rhee" not in out, out
    assert "Pellowby" not in out, out


def test_french_text_is_not_read_by_this_rule():
    out = _mask("Le général Kermadec a écrit à la chambre commerciale du tribunal de commerce.", lang="fr")
    assert "chambre commerciale" in out
