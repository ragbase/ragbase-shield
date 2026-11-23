"""0.4.5 round 2, group "robust": speed changes (B4) and the text caches (N2).

The speed changes must give the same answers as the code they replace. The old forms are copied here as the
reference and compared on many generated strings. All values are invented.
"""
import random
import re

from ragbase_shield.engine import Masker, MemoryStore
from ragbase_shield.engine import detectors as det
from ragbase_shield.engine import detectors_en_ids as dei
from ragbase_shield.engine import en_people as enp
from ragbase_shield.engine import locale as lc
from ragbase_shield.engine import masker as mk

_OLD_SIGN = re.compile(r"(?i)\b(?:paraphes?|initiales|vis[ée]s?|sign[ée]e?s?|signatures?)\b")
_OLD_REF = re.compile(r"(?i)(?:\b[nv]s?\s*/\s*|\b)r[ée]f(?:[ée]rences?)?\b")


def _old_initials_context(text: str, s: int, e: int) -> bool:
    """The 0.4.4 / round 1 form of ``masker._initials_context`` (reference)."""
    if (s > 0 and text[s - 1].isalnum()) or (e < len(text) and text[e].isalpha()):
        return False
    ls = text.rfind("\n", 0, s) + 1
    le = text.find("\n", e)
    le = len(text) if le < 0 else le
    before, after = text[ls:s], text[e:le]
    if not before.strip() and not after.strip(" \t.,-"):
        return True
    if _OLD_SIGN.search(text[ls:le]) or _OLD_REF.search(before):
        return True
    if re.search(r"[A-Z]{2,4}[ \t]*/[ \t]*$", before) or re.match(r"[ \t]*/[ \t]*[A-Z]{2,4}\b", after):
        return True
    if re.search(r"[\[(][ \t]*$", before) and re.match(r"[ \t]*\d{0,3}[ \t]*[\])\]:]", after):
        return True
    prev = re.search(r"(\S+)[ \t]*$", before)
    if prev and any(c.isdigit() for c in prev.group(1)) and re.search(r"[/\-_]", prev.group(1)):
        return True
    return False


_PIECES = ["AB", "CD", "QX", " ", "  ", "\t", "\n", "/", "-", "_", "(", ")", "[", "]", ":", ".", ",", "Ref", "réf",
           "N/Réf.", "vs/ref", "Signed", "visé", "Paraphes", "2026", "0042", "x", "Lp", " ", "\r", "ref.",
           "references", "2025-AB-0442", "Initiales", "Tab", "9", "é"]


def _random_texts(n: int, seed: int):
    rnd = random.Random(seed)
    for _ in range(n):
        yield "".join(rnd.choice(_PIECES) for _ in range(rnd.randint(1, 40)))


def test_initials_context_gives_the_answers_of_the_old_form():
    checked = 0
    for text in _random_texts(4000, 11):
        mk.drop_text_caches()
        for m in re.finditer(r"[A-Z]{2}", text):
            assert mk._initials_context(text, m.start(), m.end()) == _old_initials_context(text, m.start(), m.end()), \
                (text, m.start())
            checked += 1
    assert checked > 3000


def test_initials_context_on_a_long_line_is_the_same():
    line = " ".join(f"word{i} AB see 12/34-x" for i in range(500)) + " Ref 1 CD"
    spots = [m.span() for m in re.finditer(r"\b[A-Z]{2}\b", line)]
    got = [mk._initials_context(line, s, e) for s, e in spots]
    assert got == [_old_initials_context(line, s, e) for s, e in spots]


def _old_lower_seen(text: str, word: str) -> bool:
    return bool(re.search(r"(?<![\w'’\-.@/])" + re.escape(word.lower()) + r"(?![\w'’\-@/]|\.\w)", text))


def test_prose_words_give_the_answers_of_the_one_search_per_word():
    rnd = random.Random(5)
    words = ["loop", "Loop", "base", "trails", "o'neil", "x-ray", "mehta", "flow"]
    glue = [" ", ".", "@", "/", "-", "'", "’", ",", "\n", ". ", ".x", "a", "_", "2"]
    for _ in range(3000):
        text = "".join(rnd.choice(words) + rnd.choice(glue) for _ in range(rnd.randint(1, 12)))
        prose = enp._prose_words(text)
        for w in words:
            assert (w.lower() in prose) == _old_lower_seen(text, w), (text, w)


def test_verb_rule_reads_many_words_with_one_pass():
    b = lc.bundle("en")
    text = "Loop the team in. Base it on facts. " + "plain words here. " * 50 + "we loop back on base pay."
    seen: dict = {}
    end = len(text)  # no preposition after the surname: only the lower-case use decides
    assert enp._verb_at_sentence_start(text, "Loop", end, b, seen) is True
    assert enp._verb_at_sentence_start(text, "Base", end, b, seen) is True
    assert enp._verb_at_sentence_start(text, "Trails", end, b, seen) is False
    # repair of round 2 (speed): the first few words are searched one by one; a text that asks for many different
    # words gets the one pass over all its words
    for w in ("Plain", "Words", "Here", "Team", "Facts", "Back", "Pay", "We", "On", "It"):
        enp._verb_at_sentence_start(text, w, end, b, seen)
    assert enp._PROSE_WORDS_KEY in seen


def test_resolve_and_apply_keep_their_answers_with_many_names():
    # many people and companies in one text: the set lookups of _resolve and _apply give the same output as
    # one mask per paragraph would give codes for (no lost or doubled entity)
    rnd = random.Random(3)
    given = ["Aldwin", "Brisa", "Corvin", "Delwyn", "Ebba", "Faraday", "Gwyneira", "Hadrian"]
    sur = ["Quennell", "Rathbone", "Sowerby", "Tregear", "Ullathorne", "Varley", "Winstanley", "Yelland"]
    paras = [f"Mr {rnd.choice(given)} {rnd.choice(sur)} met {rnd.choice(sur)} Logistics Ltd on 3 May 2026."
             for _ in range(300)]
    st = MemoryStore(locale="en")
    res = Masker(st, locale="en", use_ner=False).mask("\n".join(paras))
    codes = [e.code for e in res.new_entities]
    assert len(codes) == len(set(codes)) == len(st.all())


def test_mask_leaves_no_client_text_in_the_speed_caches():
    text = "Dear Ms Quennell, our client Corvin Rathbone of 12 Mill Lane, Leeds LS2 7QA, paid on 3 May 2026. " * 3
    Masker(MemoryStore(locale="en"), locale="en", use_ner=False).mask(text)
    assert lc._LAST_SCORES[0] is None
    assert dei._LAST_FRENCH[0] is None
    assert mk._LINE_MEMO[0] is None
    assert det._us_addr_matches.cache_info().currsize == 0
    assert mk._casual_text.cache_info().currsize == 0
    assert enp._parse.cache_info().currsize == 0


def test_mask_output_is_the_same_twice_after_the_caches_are_dropped():
    text = ("From: CR\nRef: CR/AB/2026-0042\nCorvin Rathbone (CR) wrote to Brisa Sowerby. Loop Sowerby in.\n"
            "Signed: CR\n")
    a = Masker(MemoryStore(locale="en"), locale="en", use_ner=False).mask(text).text
    b = Masker(MemoryStore(locale="en"), locale="en", use_ner=False).mask(text).text
    assert a == b
