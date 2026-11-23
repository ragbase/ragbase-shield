"""0.4.5 round 2 close-out (numbers, references, addresses), point M1: a legal term readable in a run of the text
masker and coded in a folder run.

Cause found: not the service path. The walk that keeps a person of the file out of party X of a cited case ("We act
for Mr A and B v C [cite]") did not stop at the end of the sentence: after "We act for Ms <Name>." every capitalised
word up to " v " was read as the name, so the first party of the NEXT sentence's citation lost its protection and a
company party ("G.B. <Name> Furniture Co.") got a company code. In a folder that code then spread to the legal term
built on the case name ("a <Name> demand") in every document. The walk now stops at a word of 4 letters or more
that ends with a full stop. Invented names; the reporter forms are public citation forms.
"""
from __future__ import annotations

import pytest

from ragbase_shield.engine import Masker, MemoryStore


def _mask(text: str, store=None) -> str:
    return Masker(store or MemoryStore(locale="en"), locale="en", use_ner=False).mask(text).text


@pytest.mark.parametrize("text, kept", [
    ("We act for Ms Delphine Quarrington. Under G.B. Harlowe Furniture Co. v. Coastal Surety Co., 212 S.W.3d 880 "
     "(Tex. App. 2006), the insurer must accept.", "G.B. Harlowe Furniture Co. v. Coastal Surety Co., 212 S.W.3d 880"),
    ("We act for Mr Ansel Torvick. See Brecklande Weavers Ltd v Lyall [2014] EWCA Civ 12 for the test.",
     "Brecklande Weavers Ltd v Lyall [2014] EWCA Civ 12"),
    ("The claimant is Dr Petra Vanstone. Compare J.K. Ostlere & Co. v. Marrin, 77 F.2d 310 (5th Cir. 1935).",
     "J.K. Ostlere & Co. v. Marrin, 77 F.2d 310"),
])
def test_citation_after_a_sentence_with_a_titled_person_stays_readable(text, kept):
    out = _mask(text)
    assert kept in out, out
    assert "Quarrington" not in out and "Torvick" not in out and "Vanstone" not in out


def test_legal_term_built_on_the_case_name_is_readable_in_the_whole_folder():
    store = MemoryStore(locale="en")
    first = _mask("We act for Ms Delphine Quarrington. Under G.B. Harlowe Furniture Co. v. American Indemnity Co., "
                  "212 S.W.3d 880 (Tex. App. 2006), the insurer must accept a reasonable offer.", store)
    second = _mask("MEMO\n\nThe Harlowe demand expired on 4 May. A second Harlowe demand letter was sent.\n"
                   "Ms Quarrington agreed.", store)
    assert "Harlowe Furniture Co." in first
    assert second.count("Harlowe demand") == 2 and "Quarrington" not in second


@pytest.mark.parametrize("text, gone", [
    ("We act for Mr Ansel Torvick and Brecke v Lyall [2014] EWCA Civ 12 is against us.", "Torvick"),
    ("Ms Ines Garrowaye (Garrowaye Looms Ltd) v Tulle [2015] EWHC 3 (Ch) was struck out.", "Garrowaye Looms"),
    ("Mr J. Ostlere v Marrin [2001] EWCA Civ 44 was his own appeal.", "Ostlere"),
])
def test_person_of_the_file_right_before_the_case_name_is_still_masked(text, gone):
    assert gone not in _mask(text)
