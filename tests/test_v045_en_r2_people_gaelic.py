"""v0.4.5 round 2, English person names, kind K03: Irish and Scottish Gaelic surname particles.

Rule (Irish naming rules of An Caighdeán Oifigiúil; Scottish Gaelic Orthographic Conventions): Mac, Mag, Nic, Mhic,
Ó, Ní, Uí, Ua, Bean Uí, with the article "an" / "na" / "a'" or "Giolla" / "Gille", continue a surname; the name word
after them may carry an initial mutation (t-prothesis "tS", h-prothesis "hE", eclipsis "bhF", "nD", lenition "Ch").
The plain Irish form "Mac" + an unmutated name word is a surname after a given name or a title, or when the name word
has Gaelic spelling. The person span runs over the particles; one person keeps one code. A plain "Mac" before an
ordinary word is not read here. Invented data only.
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
    out, persons = _run(["Mr Torcuil Mac an tSealgair called. Later Mr Mac an tSealgair wrote to us. "
                         "The appeal was heard by Lorcán Mac Giolla Chríost, a director.\n"])
    assert "Torcuil Mac an tSealgair" in persons and "Mac an tSealgair" in persons
    assert "Lorcán Mac Giolla Chríost" in persons
    assert "tSealgair" not in out
    codes = {w.strip(".,") for w in out.split() if w.startswith("PERSON_")}
    assert len(codes) == 2


def test_scottish_article_a_and_plain_mac():
    out, persons = _run(["Witnesses: Peigi Nic a' Ghobhainn and Ruairidh Mac a' Phì. "
                         "The buyer is Donncha Mac Carrthaigh. Mr Mac Conghaile also signed.\n"])
    assert "Peigi Nic a' Ghobhainn" in persons and "Ruairidh Mac a' Phì" in persons
    assert "Donncha Mac Carrthaigh" in persons and "Mac Conghaile" in persons


def test_o_with_h_prothesis_and_eclipsis():
    out, persons = _run(["Tomás Ó hEadhra and Sorcha Ní Chathasaigh signed. Colm Ó bhFearghail witnessed.\n"])
    assert "Tomás Ó hEadhra" in persons and "Sorcha Ní Chathasaigh" in persons
    assert any(p.endswith("Ó bhFearghail") for p in persons)


def test_married_form_and_nic_an():
    out, persons = _run(["Bean Uí Dhubhshláine attended with Ms Nic an tSealgair.\n"])
    assert "Bean Uí Dhubhshláine" in persons and "Nic an tSealgair" in persons


def test_plain_mac_before_a_word_is_not_a_gaelic_name():
    out, persons = _run(["Bring the Mac charger and the Nic Cage film. The Mac Studio is in the cupboard.\n"])
    assert "Mac charger" not in persons and "Nic Cage" not in persons and "Mac Studio" not in persons


def test_firm_name_is_left_to_the_company_rules():
    out, persons = _run(["We instructed Ó Dálaigh & Co on the sale.\n"])
    assert "Ó Dálaigh" not in persons
