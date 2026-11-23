"""v0.4.5 round 2 repair (review "law_french" B2 and S5, review "general_speed_diff" S4).

1. Every eponym of the glossary list stays readable before its head noun. 0.4.4 kept "Alford plea", "Ogden
   tables", "Jameel abuse", "Corwin cleansing" and "Mathews balancing" readable; the larger first-name list of
   round 1 masked them. The list test below reads the lexicon file itself, so a new entry is tested at once.
2. The Court of Justice of the European Union: a case cited with its ECLI, its European Court Reports page or its
   case number in brackets is a published case; its name stays readable.
Invented persons only; the cases and the eponyms are public.
"""
from __future__ import annotations

import pytest

from ragbase_shield.engine import Masker, MemoryStore
from ragbase_shield.engine.lexicon import read_lines


def _mask(text: str, locale: str = "en") -> str:
    return Masker(MemoryStore(locale=locale), locale=locale, use_ner=False).mask(text).text


def _entries():
    out = []
    for line in read_lines("en_legal_eponyms.txt"):
        parts = [x.strip() for x in line.split("|")]
        if len(parts) >= 3 and parts[0]:
            out.append((parts[0], [h.strip() for h in parts[2].split(",") if h.strip()]))
    return out


def test_the_list_has_the_regressions_of_round_1():
    names = {n for n, _ in _entries()}
    assert {"Alford", "Ogden", "Jameel", "Corwin", "Mathews", "McKenzie", "Newton", "Lucas", "Benjamin",
            "Isaac Wunder", "Marvin", "Sabine Pilot", "Revlon", "Jackson", "Scott"} <= names


@pytest.mark.parametrize("name, heads", _entries())
def test_every_glossary_eponym_stays_readable_before_its_head_noun(name, heads):
    for head in heads[:2]:
        art = "an" if name[0] in "AEIOU" else "a"
        text = f"The judge then considered {art} {name} {head} in this matter.\n"
        assert _mask(text) == text, text


@pytest.mark.parametrize("text", [
    "The defendant entered an Alford plea.\n", "The Ogden tables apply to the loss.\n",
    "The claim is a Jameel abuse.\n", "Corwin cleansing applies to the vote.\n",
    "The Mathews balancing test applies.\n", "She came with a McKenzie friend.\n",
    "The Jackson reforms changed the costs rules.\n", "The court ordered a Scott schedule.\n",
])
def test_eponym_sentences_of_the_reviews(text):
    assert _mask(text) == text


def test_a_person_with_the_name_of_a_weak_eponym_is_still_masked():
    out = _mask("We act for Mr Alford Brackenthwaite. Mr Ogden Hartsell wrote. Ms Jameel Thistlewood-Garroway replied.\n")
    assert "Brackenthwaite" not in out and "Hartsell" not in out and "Thistlewood" not in out


@pytest.mark.parametrize("text", [
    "Case C-362/14 Maximillian Schrems v Data Protection Commissioner EU:C:2015:650\n",
    "Nils Svensson v Retriever Sverige AB (Case C-466/12)\n",
    "In Case C-415/93 Jean-Marc Bosman v Royal Club Liégeois [1995] ECR I-4921 the Court held so.\n",
    "See Seda Kücükdeveci v Swedex (Case C-555/07), at paragraph 21.\n",
])
def test_court_of_justice_case_names_stay_readable(text):
    assert _mask(text) == text


def test_a_person_of_the_file_before_a_case_number_of_the_file_is_masked():
    out = _mask("We act for Maximillian Brandtner in his claim against the bank. Mr Brandtner called.\n")
    assert "Brandtner" not in out
