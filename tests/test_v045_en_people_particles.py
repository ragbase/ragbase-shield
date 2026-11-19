"""v0.4.5, English person names, kind (d): name particles and compound surnames.

- Welsh patronymics "ap", "ab", "ferch", "verch"; Irish "Ní", "Ó", "Uí" (with their accent); "St." / "St", "Van",
  "De" written with a capital inside a name; hyphenated surnames; names in capitals ("NAME AP NAME");
- "X ap Y", "X ferch Y", "X Ní Y", "X Ó Y" are a person even when the lexicon does not know X;
- Spanish "y" joins two surnames only after a surname, never right after a first name ("31 Rhys y Bont" is a
  street, not "Rhys y Bont" the person).

Invented data only.
"""
from __future__ import annotations

from ragbase_shield.engine import Masker, MemoryStore


def _run(texts: list[str], lang: str = "en") -> tuple[str, list[str]]:
    m = Masker(MemoryStore(locale=lang), locale=lang, use_ner=False)
    res = None
    for t in texts:
        res = m.mask(t)
    last = texts[-1]
    return res.text, [last[s.start:s.end] for s in res.spans if s.kind == "PERSON"]


def test_welsh_patronymic_after_a_title():
    out, persons = _run(["Mr and Mrs ap Rhydderch attended the inspection with their surveyor."])
    assert "ap Rhydderch" in persons


def test_welsh_patronymic_with_an_unknown_first_name():
    out, persons = _run(["The deed was signed by Iolo ap Gwynfor and Mererid ferch Gwynfor on 1 June 2026."])
    assert "Iolo ap Gwynfor" in persons and "Mererid ferch Gwynfor" in persons


def test_name_in_capitals_with_a_particle():
    out, persons = _run(["PARTIES\n(1) DAFYDD AP RHYDDERCH and BRONWEN AP RHYDDERCH both of Ty Hir\n"])
    assert "DAFYDD AP RHYDDERCH" in persons and "BRONWEN AP RHYDDERCH" in persons


def test_irish_particles_with_accents():
    out, persons = _run(["We act for Ms Aoibheann Ní Dhubhghaill and Mr Fergal Ó Murchadha. Tadhg Ó Murchú signed."])
    assert "Aoibheann Ní Dhubhghaill" in persons and "Fergal Ó Murchadha" in persons
    assert "Tadhg Ó Murchú" in persons


def test_saint_particle_and_hyphenated_surname():
    out, persons = _run(["Dear Ms. St. Aubyn-Pellow,\nWe write about Marguerite St. Aubyn-Pellow and her lease."])
    assert "St. Aubyn-Pellow" in persons and "Marguerite St. Aubyn-Pellow" in persons


def test_spanish_y_only_between_surnames():
    out, persons = _run(["Juan Carlos Ibarra y Montoya attended.\nRhosyn Cottage\n31 Rhys y Bont\nChester\n"])
    assert "Juan Carlos Ibarra y Montoya" in persons
    assert not any(p.startswith("Rhys") for p in persons)


def test_particle_words_in_ordinary_text_are_not_names():
    out, persons = _run(["The AP style guide applies ab initio. The Associated Press (AP) reported it. "
                         "St. Albans Road is closed."])
    assert not persons


def test_french_particles_keep_their_rules():
    fr = "Mme Aoife de La Rochère et M. Fergal du Pradel ont signé le 3 mai 2026 à Lyon."
    out, persons = _run([fr], lang="fr")
    assert "Lyon" in out
