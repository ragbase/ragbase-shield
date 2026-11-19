"""v0.4.5 round 2, English person names, kind K03: Irish and Scottish Gaelic surname particles.

Rule (Irish naming rules of An Caighdeán Oifigiúil; Scottish Gaelic Orthographic Conventions): Mac, Mag, Nic, Mhic,
Ó, Ní, Uí, Ua, Bean Uí, with the article "an" / "na" or "Giolla" / "Gille", continue a surname; the name word after
them may carry an initial mutation (t-prothesis "tS", h-prothesis "hA", eclipsis "bhF", "nG", lenition "Bh"). The
person span runs over the particles; one person keeps one code. A plain "Mac" before an ordinary word is not read
here. Invented data only.
"""
from __future__ import annotations

from ragbase_shield.engine import Masker, MemoryStore


def _run(texts: list[str]) -> tuple[str, list[str]]:
    m = Masker(MemoryStore(locale="en"), locale="en", use_ner=False)
    res = None
    for t in texts:
        res = m.mask(t)
    last = texts[-1]
    return res.text, [last[s.start:s.end] for s in res.spans if s.kind == "PERSON"]


def test_mac_an_with_t_prothesis_and_one_code():
    out, persons = _run(["Mr Ruaraidh Mac an tSaoir called. Later Mr Mac an tSaoir wrote to us.\n"])
    assert "Ruaraidh Mac an tSaoir" in persons and "Mac an tSaoir" in persons
    assert "tSaoir" not in out
    codes = [w for w in out.split() if w.startswith("PERSON_")]
    assert len(set(codes)) == 1


def test_giolla_inner_word_and_lenition():
    out, persons = _run(["The appeal was heard by Tadhg Mac Giolla Bhríde, a director.\n"])
    assert "Tadhg Mac Giolla Bhríde" in persons


def test_o_with_h_prothesis_and_eclipsis():
    out, persons = _run(["Seán Ó hAodha and Máire Ní Bhraonáin signed. Pádraig Ó bhFlannagáin witnessed.\n"])
    assert "Seán Ó hAodha" in persons and "Máire Ní Bhraonáin" in persons
    assert any(p.endswith("Ó bhFlannagáin") for p in persons)


def test_married_form_and_nic_an():
    out, persons = _run(["Bean Uí Chonaill attended with Ms Nic an tSaoir.\n"])
    assert "Bean Uí Chonaill" in persons and "Nic an tSaoir" in persons


def test_plain_mac_before_a_word_is_not_a_gaelic_name():
    out, persons = _run(["Bring the Mac charger and the Nic Cage film to the office.\n"])
    assert "Mac charger" not in persons and "Nic Cage" not in persons


def test_firm_name_is_left_to_the_company_rules():
    out, persons = _run(["We instructed Ó Dubhthaigh & Co on the sale.\n"])
    assert "Ó Dubhthaigh" not in persons
