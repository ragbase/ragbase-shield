"""v0.4.5 (legal, kind b): a state, a country or a city is not a company. Invented data only.

Rules tested:
- "<Name> LLC, a <jurisdiction> limited liability company" / "a <jurisdiction> corporation": the jurisdiction is
  the place of incorporation (US and UK drafting usage; state names from USPS Publication 28), not a company, so
  it is not masked in the rest of the dossier ("District of <state>", "<state> Class");
- court seats ("Family Court sitting at <town>", HMCTS names), US judicial districts (28 U.S.C. chapter 5) and the
  caption lines in capitals ("STATE OF <STATE> ) ss.:") stay readable;
- NHS trusts and health boards (NHS England organisation names) are public bodies;
- a real company whose name holds a place ("<Place> Timber Ltd") is still masked; French texts never reach
  these rules.
"""
from __future__ import annotations

import pytest

from ragbase_shield.engine import Masker, MemoryStore
from ragbase_shield.engine import locale as lc
from ragbase_shield.engine.normalize import fold, tokens


def protected(text: str) -> list[str]:
    f = fold(text)
    iv = lc.protected_intervals_en(text, f, tokens(f.text))
    return [text[s:e] for s, e in zip(iv._starts, iv._ends)]


def orgs(text: str) -> list[str]:
    return [text[s.start:s.end] for s in lc.detect_names_en(text) if s.kind == "ORG"]


def masker() -> Masker:
    return Masker(MemoryStore(locale="en"), locale="en", language="en", use_ner=False)


@pytest.mark.parametrize("text, place", [
    ("Quentavo Systems, Inc., a Nevada corporation, signed the lease.", "Nevada"),
    ("Brasklin Holdings LLC, an Oregon limited liability company, signed.", "Oregon"),
    ("Vantorel Partners LP, a New Jersey limited partnership, signed.", "New Jersey"),
    ("Kestrow Ltd, a company incorporated in England and Wales, signed.", "England"),
    ("Orlay Trust, a Delaware statutory trust, signed.", "Delaware"),
])
def test_place_of_incorporation_is_not_a_company(text, place):
    assert not any(place in o for o in orgs(text))


def test_place_is_not_masked_in_the_rest_of_the_dossier():
    m = masker()
    first = m.mask("Brasklin Holdings LLC, an Oregon limited liability company, is the defendant.").text
    second = m.mask("The case is before the United States District Court for the District of Oregon. "
                    "The Oregon Class has 300 members and the State of Oregon is not a party.").text
    assert "Brasklin" not in first and "Oregon limited liability company" in first
    assert second.count("Oregon") == 3


def test_company_named_after_a_place_is_still_masked():
    out = masker().mask("Oregon Timber Ltd and Ohio Holdings LLC signed. Ohio Holdings LLC paid.").text
    assert "Timber" not in out and "Ohio Holdings" not in out


@pytest.mark.parametrize("text, part", [
    ("The hearing is listed before the Family Court sitting at Kettlewick next week.", "Family Court sitting at Kettlewick"),
    ("IN THE FAMILY COURT SITTING AT KETTLEWICK", "FAMILY COURT SITTING AT KETTLEWICK"),
    ("The motion is pending in the Northern District of Ohio this term.", "Northern District of Ohio"),
    ("UNITED STATES DISTRICT COURT\nSOUTHERN DISTRICT OF OHIO", "SOUTHERN DISTRICT OF OHIO"),
    ("STATE OF NEW MEXICO ) ss.:", "STATE OF NEW MEXICO"),
    ("COUNTY OF ORANGE )", "COUNTY OF ORANGE"),
    ("She works at Kettlewick Teaching Hospitals NHS Foundation Trust as a nurse.",
     "Kettlewick Teaching Hospitals NHS Foundation Trust"),
    ("He was treated by Glanmor University Health Board last year.", "Glanmor University Health Board"),
])
def test_court_seats_districts_and_public_bodies_are_protected(text, part):
    assert any(part in p for p in protected(text))


def test_nhs_trust_does_not_make_its_town_a_company():
    m = masker()
    m.mask("I work at Kettlewick Teaching Hospitals NHS Foundation Trust.")
    out = m.mask("The children live in Kettlewick with their father.").text
    assert "Kettlewick" in out


def test_private_company_with_district_word_is_not_protected():
    assert not any("Brasklin" in p for p in protected("Brasklin District Supplies Ltd sent the invoice."))


def test_french_text_keeps_its_rules():
    m = Masker(MemoryStore(locale="fr"), locale="fr", language="fr", use_ner=False)
    out = m.mask("La société Brasklin Holdings SAS, société de droit du Delaware, a assigné "
                 "Mme Odile Ferrand devant le tribunal judiciaire de Lyon.").text
    assert "Brasklin" not in out and "Ferrand" not in out
    assert "tribunal judiciaire de Lyon" in out


@pytest.mark.parametrize("text, name", [
    ("Pending in the Northern District of Ohio Magistrate Judge Pemberly ruled.", "Pemberly"),
    ("Before the Family Court sitting at Leeds District Judge Varga made an order.", "Varga"),
    ("DISTRICT OF BRASKLIN HOLDINGS", "BRASKLIN"),
])
def test_district_and_seat_protect_the_place_only(text, name):
    assert not any(name in p for p in protected(text))
