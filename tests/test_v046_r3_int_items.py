"""0.4.5 round 3, integration: review items that no file group owned. Invented names only."""
from __future__ import annotations

import pytest

from ragbase_shield.engine import Masker, MemoryStore


def _rapide(text: str) -> str:
    return Masker(MemoryStore(locale="en"), locale="en", language="en", use_ner=False).mask(text).text


@pytest.mark.parametrize("text, term, names", [
    ("The claim is brought by Kaverion Thistlewood against Quillfern Holdings Ltd (collectively, the Parties). "
     "The Parties agreed to stay the claim.", "the Parties", ("Kaverion", "Thistlewood", "Quillfern")),
    ("Kaverion Thistlewood, Ottrella Varnock and Quillfern Holdings Ltd (collectively, the Defendants) appealed. "
     "The Defendants lost.", "the Defendants", ("Kaverion", "Thistlewood", "Ottrella", "Varnock", "Quillfern")),
])
def test_l09_a_collective_defined_term_stays_readable_and_the_names_are_masked(text, term, names):
    out = _rapide(text)
    assert out.count(term) == 1 and out.count(term.replace("the", "The", 1)) == 1, out
    for word in names:
        assert word not in out, out
