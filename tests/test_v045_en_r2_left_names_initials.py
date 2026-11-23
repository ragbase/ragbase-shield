"""0.4.5 round 2 close-out (persons and organisations), point P2 of LOST_VS_BASE.md: the initials of a person of the
text in brackets after a status, a date or a lower-case word ("Dorothea Pellow | in_review (DP)", "signed_off
2026-02-05 (DP)") name that person. 0.4.4 masked them; round 1 (review B3 of the people rules) accepted "(XX)" only
right after the person's own name, so a defined term such as "the Share Purchase Agreement (SPA)" is never read as
initials, and these forms became readable.

The rule kept from round 1: "(XX)" after a capitalised word (the label of a defined term: "the Asset Purchase
Agreement (SPA)", "The Escrow Letter (RK)") or after words whose first letters spell XX ("the share purchase
agreement (SPA)") is not initials. A common abbreviation in brackets ("(US)", "(DO)", "(CR)") counts only when its
line also holds the name of the person whose initials it is (a row of a table or of a log). Invented names only.
"""
from __future__ import annotations

import pytest

from ragbase_shield.engine import Masker, MemoryStore


def _mask(text: str, lang: str = "en") -> str:
    return Masker(MemoryStore(locale=lang), locale=lang, use_ner=False).mask(text).text


@pytest.mark.parametrize("text, group", [
    ("Owner | Status\nDorothea Pellow | in_review (DP)", "DP"),
    ("Owner,Status\nDorothea Pellow,signed_off 2026-02-05 (DP)", "DP"),
    ("Prepared by Dorothea Pellow, 4 March 2026 (DP)", "DP"),
    ("Owner: Dorothea Pellow. Status: in review (DP).", "DP"),
    ("Harriet Quellbrook checked the draft. Version 3 approved (HQ) and sent on.", "HQ"),
    ("Task | Owner | Note\nFile the bundle | Imogen Arkwright | done 12/03/2026 (IA)", "IA"),
])
def test_initials_of_a_person_in_brackets_after_a_status_or_date(text, group):
    out = _mask(text)
    assert f"({group})" not in out, out


@pytest.mark.parametrize("text, group", [
    ("Owner | Status\nDorothea Okpara | in_review (DO)", "DO"),
    ("Owner, Status, Note\nCelia Ruskin, signed_off 2026-02-05 (CR), ok", "CR"),
])
def test_abbreviation_shaped_initials_in_the_row_of_their_person(text, group):
    out = _mask(text)
    assert f"({group})" not in out, out


def test_defined_term_labels_in_brackets_stay_readable():
    text = ("Simone Padgett-Ashe and Rhian Kemp will join the call.\n"
            "The Asset Purchase Agreement (SPA) is dated 2 March 2026. The Escrow Letter (RK) is attached. "
            "Under the share purchase agreement (SPA) the price is fixed.")
    out = _mask(text)
    assert out.count("(SPA)") == 2, out
    assert "(RK)" in out, out


def test_abbreviation_in_brackets_without_its_person_on_the_line_stays_readable():
    text = ("Una Sorley leads the team.\n"
            "Sales in the region rose by 4 % (US) and fell in Europe.\n"
            "Status of the order: credit note issued (CR).")
    out = _mask(text)
    assert "(US)" in out and "(CR)" in out, out


def test_initials_of_nobody_stay_readable():
    out = _mask("Dorothea Pellow | in_review (QZ)")
    assert "(QZ)" in out, out


def test_french_brackets_are_not_touched():
    out = _mask("Mme Dorothée Pellerin a relu le projet le 4 mars 2026 (DP). Le contrat de vente (CV) est joint.",
                lang="fr")
    assert "(CV)" in out
