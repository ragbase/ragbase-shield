"""0.4.5, close-out of round 2 (persons and organisations), point N8: private bodies and their rule books.

- Clubs, societies, associations and pension schemes were no company heads of the English rules, so "<Name> Golf
  Club", "<Name> Housing Association" or "<Name> Pension Scheme" stayed readable in every engine. They are company
  heads now, but only with a word of their own name: "the Royal Society", "the Residents Association" and "the Golf
  Club" name no company.
- The statute pattern of round 1 (``locale._ACT_RE``) took up to six capitalised words before "Rules" or
  "Regulations" as law, so the owner of a private rule book ("the <Name> Golf Club Rules") and even a person
  ("Counsel <Given> <Surname> Rules of Court") were protected as law. Now only "Rules", "Regulations" or "Code" (and
  its year) of a private rule book is protected: a person or a private body is never law. Public rule books keep
  their whole protection.

All texts are invented."""
from __future__ import annotations

import pytest

from ragbase_shield.engine import Masker, MemoryStore
from ragbase_shield.engine import locale as lc


def _mask(text: str, locale: str = "en") -> str:
    return Masker(MemoryStore(locale=locale), locale=locale, use_ner=False).mask(text).text


@pytest.mark.parametrize("text, name, kept", [
    ("Under the Kestrelwood Pension Scheme Rules the trustees decide.", "Kestrelwood", "Rules the trustees"),
    ("The Halberton Golf Club Rules allow guests on Sundays.", "Halberton", "Rules allow"),
    ("Rule 7 of the Corriemoor Residents Association Rules was breached.", "Corriemoor", "Rule 7 of the"),
    ("The Ashcombe Academy Trust Regulations apply to staff.", "Ashcombe", "Regulations apply"),
    ("The Brightwater Sailing Club Rules 2019 say so.", "Brightwater", "Rules 2019 say"),
    ("Clause 3 of the Quellingham Bowls Club Code of Conduct was breached.", "Quellingham", "Code of Conduct"),
])
def test_the_owner_of_a_private_rule_book_is_masked_and_the_rules_stay(text, name, kept):
    out = _mask(text)
    assert name not in out and kept in out, out


@pytest.mark.parametrize("text, name", [
    ("The Halberton Golf Club allows it.", "Halberton"),
    ("Kestrelwood Pension Scheme members were told in May.", "Kestrelwood"),
    ("Brindlewood Housing Association is the landlord.", "Brindlewood"),
    ("The Quellingham Bowls Club and the Quarrendon Model Railway Society meet on Fridays.", "Quellingham"),
    ("The Quellingham Bowls Club and the Quarrendon Model Railway Society meet on Fridays.", "Society"),
])
def test_a_member_body_with_its_own_name_is_a_company(text, name):
    out = _mask(text)
    assert name not in out, out


def test_a_person_before_rules_is_no_law():
    out = _mask("Counsel Ansel Torvikson Rules of Court were cited.")
    assert "Torvikson" not in out and "Rules of Court" in out, out


@pytest.mark.parametrize("text", [
    "Rule 4 of the Civil Procedure Rules 1998 applies.",
    "The Football Association Rules apply.",
    "The LCIA Rules govern the arbitration.",
    "Under the Pension Protection Fund Rules the levy is due.",
    "The Insolvency (England and Wales) Rules 2016 apply.",
    "The Law Society and the Royal Society replied.",
    "The Golf Club and the Residents Association met.",
    "The Sherman Act and the Lanham Act apply.",
    "The Uniform Commercial Code governs the sale.",
    "The Jockey Club Rules of Racing apply.",
    "The Hague-Visby Rules and the York-Antwerp Rules apply.",
    "The National Housing Federation and the Local Government Association agreed.",
    "We met at the Book Club on Monday.",
    "The scheme is a defined benefit pension scheme.",
])
def test_public_rule_books_and_plain_heads_stay_readable(text):
    assert _mask(text) == text


def test_law_spans_of_the_canary_follow_the_same_rule():
    text = "The Halberton Golf Club Rules allow guests. The Civil Procedure Rules apply."
    law = lc.law_name_intervals_en(text)
    s = text.index("Halberton Golf Club")
    assert not law.overlaps(s, s + len("Halberton Golf Club"))
    s = text.index("Civil Procedure")
    assert law.overlaps(s, s + len("Civil Procedure"))


@pytest.mark.parametrize("text, expected", [
    ("Le règlement du Golf Club de Halberton s'applique.", "Le règlement du Golf Club de Halberton s'applique."),
    ("L'association Corriemoor Residents Association a écrit au bailleur.",
     "L'association SOCIETE_A a écrit au bailleur."),
])
def test_french_is_unchanged(text, expected):
    assert _mask(text, "fr") == expected
