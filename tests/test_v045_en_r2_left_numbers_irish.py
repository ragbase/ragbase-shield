"""0.4.5 round 2 close-out (numbers, references, addresses), point M7: Irish addresses with no street.

An Post writes a rural address as townland, locality or post town, county and Eircode; about a third of Irish
addresses have no house number and no street. The street reader found nothing there and the name rules made
company and person codes of the townland and the county. Now "Co." or "County" before one of the 32 counties of
the island, or an Eircode (routing key of 3 characters, then 4), ends ONE address span. "Co. <county>" alone is a
place and stays readable. English text only. All places and codes are invented or public county names.
"""
from __future__ import annotations

import pytest

from ragbase_shield.engine import Masker, MemoryStore


def _res(text: str, lang: str = "en"):
    return Masker(MemoryStore(locale=lang), locale=lang, use_ner=False).mask(text)


def _addresses(text: str) -> list[str]:
    return [text[s.start:s.end] for s in _res(text).spans if s.kind == "ADDRESS"]


@pytest.mark.parametrize("text, address", [
    ("She lives at Knockbrack Upper, Glenties, Co. Donegal, F94 XK2P.", "Knockbrack Upper, Glenties, Co. Donegal, F94 XK2P"),
    ("Address: Tullynahinch, Carrick, Co. Leitrim N41 T2W8", "Tullynahinch, Carrick, Co. Leitrim N41 T2W8"),
    ("The lands at Derrynacross East, Scarriff, Co. Clare are in the folio.", "Derrynacross East, Scarriff, Co. Clare"),
    ("The deceased, late of Lisnagreggan, Castlerea, Co. Roscommon, died in 2023.", "Lisnagreggan, Castlerea, Co. Roscommon"),
    ("The farm at Gortnaskehy, Templemore, County Tipperary was sold.", "Gortnaskehy, Templemore, County Tipperary"),
    ("situate at Killeenbane, Enniscrone, Co. Sligo F26 X2K7 (the Property)", "Killeenbane, Enniscrone, Co. Sligo F26 X2K7"),
    ("between Tomas Reddin of Gurteenroe, Loughrea, Co. Galway and the Bank", "Gurteenroe, Loughrea, Co. Galway"),
    ("Deliver to: Tullyvarraga, Cootehill, Co. Cavan\nH16 PK81\nIreland", "Tullyvarraga, Cootehill, Co. Cavan\nH16 PK81"),
])
def test_irish_address_without_street_is_one_span(text, address):
    assert _addresses(text) == [address]
    out = _res(text).text
    assert out.count("ADDRESS_") == 1 and "COMPANY_" not in out


def test_person_before_the_townland_keeps_the_own_code():
    text = "Mr Fiachra Dolan, Cloonfadda West, Ballyhaunis, Co. Mayo, F35 PX28 is the owner."
    spans = [(s.kind, text[s.start:s.end]) for s in _res(text).spans]
    assert spans == [("PERSON", "Fiachra Dolan"), ("ADDRESS", "Cloonfadda West, Ballyhaunis, Co. Mayo, F35 PX28")]


def test_eircode_after_its_cue_is_masked():
    assert _addresses("The farm is in the folio (Eircode E41 D3F8).") == ["E41 D3F8"]
    assert _addresses("Eircode: V94 T2XK") == ["V94 T2XK"]


@pytest.mark.parametrize("text", [
    "He lives in Co. Kerry and she is from County Clare.",
    "The Circuit Court, County Kildare sat on Monday.",
    "Under the Act, Co. Meath applies the same rule.",
    "The respirators were N95 FFP2 grade and the form was P45 XK2P.",
    "We act in Cork, Limerick, Co. Clare for the bank.",
])
def test_county_alone_and_look_alikes_are_no_address(text):
    assert _addresses(text) == []


@pytest.mark.parametrize("text", [
    "He lives in Co. Kerry.", "She is from County Clare.", "The lands are in Co. Down and Co. Tyrone.",
])
def test_county_name_after_co_is_a_place_not_a_person(text):
    assert _res(text).text == text


def test_role_or_trade_before_the_county_is_no_townland():
    for text in ("Ms Orla Feenane, Solicitor, Co. Galway attended.", "The Vendor, Co. Meath, and the Purchaser signed.",
                 "Witness: Padraig Mollane, Farmer, Co. Offaly."):
        assert _addresses(text) == [], text


@pytest.mark.parametrize("text", [
    "The parts were Gasket, A12 X9K2 and Valve, F35 PX28.",
    "Route N17, Co. Galway was closed. See Table 2, Co. Mayo figures.",
    "Hartnett Brothers, Co. Cork supplied the feed.",
    "Unlike Leitrim, Co. Sligo has a coast. Meanwhile, Co. Louth grew.",
    "Per the Schedule, Co. Wexford lands pass to the son.",
])
def test_parts_lists_roads_firms_and_prose_are_no_address(text):
    assert _addresses(text) == []


def test_county_town_and_eircode_is_an_address():
    assert _addresses("Send it to Galway, H91 XK2P by post.") == ["Galway, H91 XK2P"]
    assert _addresses("Her home is Rathmoreen, Co. Kerry.") == []  # one name and a county in prose: left as it was
    assert _addresses("Address: Rathmoreen, Co. Kerry\nTel: none") == ["Rathmoreen, Co. Kerry"]


def test_company_word_co_is_not_a_county_word():
    out = _res("Yours faithfully,\nReddin & Co. Galway office").text
    assert "Reddin" not in out and "ADDRESS" not in out


def test_street_address_with_eircode_stays_one_span():
    text = "The office is at 5 Hume Row, Dublin 2, D02 AF30."
    assert _addresses(text) == ["5 Hume Row, Dublin 2, D02 AF30"]


def test_french_text_is_not_read_by_this_rule():
    text = "Elle demeure à Knockbrack Upper, Glenties, Co. Donegal, F94 XK2P, en Irlande."
    spans = [s for s in _res(text, "fr").spans if s.kind == "ADDRESS"]
    assert not any("Co. Donegal" in text[s.start:s.end] for s in spans)
