"""0.4.5 round 2 close-out (persons and organisations), point N1: the round 1 rule "given name before a known
surname" (``en_people.names_before_surname``) must not make a person of two ordinary words.

The false people of the big English development set (a plan name, a job title: "Deluxe Tier", "Depot Lead") were an
ordinary word before a "surname" that is itself an ordinary word, taken from another false person. General rule
(a property of English and of the public dictionary that round 2 added, ``en_dictionary.txt.gz``): before a known
surname that is an English word ("Lane", "Tier", "Holt"), a capitalised ordinary English word that is no first name
of the lists is not a given name; before any known surname, an ordinary English word that the same text also
writes in lower case as a word of prose is not a given name either ("the trial rate ... Trial Mehta"). First names of
the lists and name words that are no English word stay given names. Invented names only.
"""
from __future__ import annotations

from ragbase_shield.engine import Masker, MemoryStore


def _run(texts: list[str], lang: str = "en") -> list[str]:
    m = Masker(MemoryStore(locale=lang), locale=lang, use_ner=False)
    return [m.mask(t).text for t in texts]


def test_ordinary_word_before_a_word_surname_is_no_given_name():
    out = _run(["Tobias Lane is the tenant.", "Use the Fast Lane or the Express Lane at the depot."])[1]
    assert "Fast" in out and "Express" in out, out


def test_ordinary_words_before_a_word_surname_in_a_price_list():
    out = _run(["Contact: Ottavio Tier",
                "Starter Tier and Deluxe Tier pricing apply from June. The Silver Tier is extra."])[1]
    assert "Starter" in out and "Deluxe" in out and "Silver" in out, out


def test_word_written_in_lower_case_in_the_text_is_no_given_name_before_a_strong_surname():
    out = _run(["Ms Anjali Mehta is the claimant.",
                "The trial rate is fixed. We will Trial Mehta on the figures and check the weekly work. "
                "The report says Weekly Mehta work rose."])[1]
    assert "Trial" in out and "Weekly" in out, out


def test_real_given_names_before_known_surnames_stay_masked():
    out = _run(["Marcus Holt signed.", "On Monday Grace Holt and Fionnghuala Holt attended.",
                "Tobias Lane is the tenant.", "Later Niamh Lane will attend.",
                "Ms Anjali Mehta is the claimant.", "Yesterday Rowan Mehta also called."])
    assert "Grace" not in out[1] and "Fionnghuala" not in out[1], out[1]
    assert "Niamh" not in out[3], out[3]
    assert "Rowan" not in out[5], out[5]


def test_unknown_name_word_before_a_strong_surname_stays_a_given_name():
    out = _run(["Ms Anjali Mehta is the claimant.", "We met Quorinne Mehta at the office."])[1]
    assert "Quorinne" not in out, out


def test_french_text_is_not_read_by_this_rule():
    out = _run(["Mme Anjali Mehta est la demanderesse.", "La base de calcul de Mme Mehta est fixée."], lang="fr")[1]
    assert "base de calcul" in out and "Mehta" not in out, out


def test_unknown_given_name_at_a_cell_start_before_a_surname_that_is_a_rare_word():
    # "Spurrier" is a real surname and a word of the public dictionary: the given name before it stays a name
    out = _run(["Ms Spurrier is the in-house lawyer.", "Name | Role\nQuorinne Spurrier | Legal Counsel"])[1]
    assert "Quorinne" not in out, out
    out = _run(["Ms Spurrier is the in-house lawyer.", "The Deluxe Spurrier plan is extra."])[1]
    assert "Deluxe" in out, out
