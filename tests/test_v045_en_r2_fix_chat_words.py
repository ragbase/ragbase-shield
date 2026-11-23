"""v0.4.5 round 2 repair (review "leaks" B4, cause found on the cloud machine with three engines).

In a chat, "that's tom lol" was read as a person "tom lol" (a lower-case first name and a lower-case word that is
no English word). The folder then knew two people named Tom, so the last check no longer replaced "Tom" in other
folders (two known people with one first name: never guessed), and "lol" was masked in the whole folder. A chat
abbreviation or interjection after a first name is no surname. Invented data only.
"""
from __future__ import annotations

import pytest

from ragbase_shield.engine import Masker, MemoryStore


def _run(texts):
    m = Masker(MemoryStore(locale="en"), locale="en", use_ner=False)
    out = [m.mask(t).text for t in texts]
    return m, out


@pytest.mark.parametrize("line", [
    "feels aggressive but i guess that's tom lol", "ok ask dave pls", "that was dave haha", "ping sara asap",
    "it was tom lmao", "i told dave sooo", "blame tom tbh", "that's sara obvs",
])
def test_a_chat_word_after_a_first_name_is_no_surname(line):
    m, out = _run(["hey team\n" + line + "\nthx\n"])
    values = [e.value for e in m.store.all() if e.kind == "PERSON"]
    assert not any(" " in v for v in values), values
    word = line.split()[-1]
    assert word in out[0], out[0]


def test_the_chat_word_is_not_masked_in_the_rest_of_the_folder():
    m, out = _run(["hey team\nfeels aggressive but i guess that's tom lol\nthx\n",
                   "hey\ni never agreed to anything lol\nlol of course\nthx\n"])
    assert out[1].count("lol") == 2, out[1]


def test_a_lower_case_full_name_in_a_chat_is_still_masked():
    m, out = _run(["hi all - dave kettlewick from the depot here\nthx\n"])
    assert "kettlewick" not in out[0], out[0]


def test_french_chat_is_unchanged():
    t = "salut\nc'est tom lol\nmerci\n"
    a = Masker(MemoryStore(locale="fr"), locale="fr", use_ner=False).mask(t).text
    assert "lol" in a
