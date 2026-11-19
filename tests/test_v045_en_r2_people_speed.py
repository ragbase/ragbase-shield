"""v0.4.5 round 2, English person names: every rule of ``en_people_r2`` stays linear on long and odd text (runs of
spaces, tabs, dots, underscores, capitals, slashes; long lines with no line break). Invented data only."""
from __future__ import annotations

import time

import pytest

from ragbase_shield.engine import Masker, MemoryStore
from ragbase_shield.engine import en_people as enp
from ragbase_shield.engine import en_people_r2 as enr2
from ragbase_shield.engine import locale as lc

N = 60_000
ODD = {
    "spaces": "Name" + " " * N + "x",
    "tabs": "Print name:" + "\t" * N + "y",
    "dots": "Children " + "." * N + " z",
    "underscores": "Signature " + "_" * N,
    "capitals": " ".join(["QW"] * (N // 3)),
    "header": "From: qv <" + "q" * (N * 3),
    "present_lines": "Those present:\n" + "QW (partner)\n" * (N // 13),
    "ledger": "Date  Tkpr  Hours\n" + "01-Jan-2026  QW  " * (N // 17),
    "initials": "A. " * (N // 3) + "Brennock",
    "slashes": "Subject: " + "/".join(["Brennock"] * (N // 9)),
    "pipes": "|".join(["Attending: QW"] * (N // 14)),
    "dashes": "In attendance - " + "QW and " * (N // 7),
    "gaelic": "Mac an " * (N // 7) + "tSealgair",
    "gaelic_article": "Nic a' " * (N // 7) + "Ghobhainn",
    "chat": "hi " + "tell hazel " * (N // 11),
}


@pytest.mark.parametrize("name", sorted(ODD))
def test_round_2_rules_are_linear_on_odd_text(name):
    text = ODD[name]
    b = lc.bundle("en")
    t0 = time.perf_counter()
    enr2.legal_name_intervals(text)
    enr2.gaelic_names(text)
    enr2.dotted_initial_names(text)
    enr2.label_names(text)
    enr2.rank_names(text)
    enr2.staff_initials(text, lambda g: enp._abbrev(g, b))
    enr2.casual_extra_names(text, enp._casual_zones, enr2.chat_first_names(), lambda w: enr2._english_word(w, b))
    assert time.perf_counter() - t0 < 3.0


def test_whole_masker_on_a_long_space_run():
    text = "Print name:" + " " * 20_000 + "Ansel Varga\nAttending: QW" + " " * 20_000 + "(partner)\n"
    t0 = time.perf_counter()
    Masker(MemoryStore(locale="en"), locale="en", use_ner=False).mask(text)
    assert time.perf_counter() - t0 < 10.0
