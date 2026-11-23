"""v0.4.5 round 2 repair (review "general_speed_diff", B1): the faster scans give the same matches as the plain
scans. Each pair (pattern, first strings) used with ``normalize.finditer_at`` is checked on texts that hold every
first string in many surroundings; the eponym search and the one-word prose test are checked against the plain
forms they replace. Invented data only.
"""
from __future__ import annotations

import random

from ragbase_shield.engine import en_people as enp
from ragbase_shield.engine import en_people_r2 as enr2
from ragbase_shield.engine import locale as lc
from ragbase_shield.engine.normalize import finditer_at

PAIRS = [
    (lc._PERSON_TITLE_RE, lc._PERSON_TITLE_FIRSTS),
    (lc._TITLE_THEN_WORD_RE, lc._TITLE_FIRSTS),
    (lc._PROC_RE, lc._PROC_FIRSTS),
    (enr2._GA_RE, enr2._GA_FIRSTS),
    (enr2._RANK_RE, enr2._RANK_FIRSTS),
    (enr2._INITIALS_NAME_RE, enr2._INITIAL_FIRSTS),
]
WORDS = ["Mr", "Mrs", "Ms", "Mx", "Miss", "Dr", "Sir", "Dame", "Lord", "Lady", "In re", "IN RE", "In the Matter of",
         "Matter of", "Ex parte", "Re", "Ó", "Ní", "Uí", "Mhic", "Bean Uí", "Bean Mhic", "Mac", "Mag", "Mc", "Nic",
         "Ua", "Deputy", "Trooper", "Inspector", "Chief Inspector", "Superintendent", "Chief Superintendent",
         "Constable", "Chief Constable", "Commander", "Sheriff", "Undersheriff", "Marshal", "Deputy Marshal",
         "Investigator", "Special Agent", "Police Constable", "Detective Constable", "Detective Sergeant",
         "Detective Inspector", "PC 4127", "PC", "DC", "DS", "DI", "DCI", "PCSO", "Tpr.", "Insp.", "Supt", "Dep.",
         "T.", "K.L.", "A. B. C.", "an", "na", "a'", "Giolla", "tSealgair", "Brackenthwaite", "Hartsell", "van",
         "de", "Orla", "the", "and", "of", "v", "Co.", "Ltd", "4471", "x", "McHartsell", "MacBrack", "O'Hartsell"]
GLUE = [" ", " ", " ", "  ", "\t", "\n", ", ", ". ", ".", "-", "'", " ", "", "(", ") ", ": "]


def _texts():
    r = random.Random(20261123)
    out = []
    for _ in range(40):
        out.append("".join(r.choice(WORDS) + r.choice(GLUE) for _ in range(900)))
    out.append("")
    out.append("plain words with no capital at all, only prose and 12 numbers.\n" * 50)
    out.append("Mr " * 4000)  # dense: the helper falls back to the plain scan
    return out


def test_finditer_at_gives_the_matches_of_finditer():
    for rx, firsts in PAIRS:
        for t in _texts():
            want = [(m.start(), m.end(), m.groups()) for m in rx.finditer(t)]
            got = [(m.start(), m.end(), m.groups()) for m in finditer_at(rx, t, firsts)]
            assert got == want, (rx.pattern[:60], t[:80])


def test_eponym_search_gives_the_matches_of_the_pattern():
    r = random.Random(7)
    strong, weak = enr2._eponyms()
    names = [*strong, *weak, *enr2._TERM_DAYS, *enr2._QUARTER_DAY_PHRASES, *enr2._LAW_TERMS]
    tails = ["", "'s", "s", "-x", " order", " Term", " test", " sittings", " hearing", " plea", " tables"]
    for _ in range(6):
        t = "".join(r.choice(names) + r.choice(tails) + r.choice(GLUE) for _ in range(3000))
        want = [(m.start(), m.end(), m.lastgroup) for m in enr2._eponym_re().finditer(t)]
        got = [(m.start(), m.end(), m.lastgroup) for m in enr2._eponym_matches(t)]
        assert got == want


def test_one_word_prose_test_gives_the_answer_of_the_full_pass():
    r = random.Random(11)
    words = ["base", "rate", "chase", "marsh", "wells", "loop", "trail", "lead", "tier", "depot", "ward", "x"]
    glue = [" ", " ", ". ", ", ", "@", "/", ".", "\n", "\n\n", "-", "'", "_"]
    for _ in range(60):
        t = "".join(r.choice(words + [w.capitalize() for w in words]) + r.choice(glue) for _ in range(400))
        zones = enp._casual_zones_impl(t)
        full = enp._prose_words(t, zones)
        for many in (False, True):
            seen: dict = {}
            if many:  # more words than the one-by-one limit: the full pass answers
                for k in range(enp._ONE_WORD_MAX + 2):
                    enp._prose_word_in(t, f"zz{k}", seen)
            for w in words:
                assert enp._prose_word_in(t, w, seen) == (w in full), (w, t[:60])
