"""v0.4.5 (English only): more forms of the people a dossier already knows.

The masker calls these functions only for a text read as English (``Masker._detect``, ``lang == "en"``); French
text never reaches them. Each function takes the known people of the dossier (stored entities and the names the
rules found in this text) and returns spans; the masker gives each span the code of its person.

1. :func:`names_before_surname`: a capitalised word right before the surname of a known person is a given name
   of the same family ("Orsolwen Treloar" when "Ivor Treloar" is known). General property of English names:
   given name(s) then surname.
2. :func:`initials_mentions`: the initials of a known person ("Fee earner: HQ", "12/10/2026  HQ  0.4") in an
   initials context: after a label of a law-firm record (fee earner, author, supervisor, timekeeper...), in a time
   or billing line (a date before, hours or a rate after), declared in brackets after a name, or as in
   :func:`masker._initials_context`. Inside one text, a group that stood once in such a context is that person in
   the rest of the text too, unless it is a common English abbreviation.
3. :func:`lowercase_mentions`: the first name of a known person typed in lower case in an informal message ("hi
   wilhelmina", "fergal said"): a paragraph that starts in lower case, a "Subject:" line in lower case, or the display
   name of an e-mail header ("From: fergal <...>").

All patterns are linear: plain alternations of literal words, no nested quantifiers.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Callable, Iterable, Optional

from . import locale as lc
from . import names as nm
from .normalize import fold_word


@dataclass
class Person:
    """A known person: its value and the object the masker links a mention to (an Entity or a pending find)."""
    value: str
    owner: object
    stored: bool                      # an entity of the store (preferred over a find of this text)
    firsts: tuple = ()                # folded given names
    surname: tuple = ()               # surname words as written
    key: str = ""                     # who the person is: the folded surname, or the first name of a one-word person
    extra: dict = field(default_factory=dict)


def people(items: Iterable[tuple[str, object, bool]]) -> list[Person]:
    """Known people from ``(value, owner, stored)`` triples."""
    b = lc.bundle("en")
    out: list[Person] = []
    for value, owner, stored in items:
        value = " ".join(str(value).split())
        if not value:
            continue
        firsts, surname = nm.split_person(value)
        words = [w for w in re.findall(r"[^\W\d_][\w'’\-]*", value)]
        if not firsts and len(words) == 1 and fold_word(words[0]) in b.all_first_names:
            out.append(Person(value, owner, stored, (fold_word(words[0]),), (), fold_word(words[0])))
            continue
        key = nm.surname_key(value)
        out.append(Person(value, owner, stored, tuple(fold_word(f) for f in firsts), tuple(surname), key or ""))
    return out


def _pick(cands: list[Person]) -> Optional[Person]:
    """The one person behind a form: people with a surname win over one-word people; two different surnames
    are never guessed; a stored entity wins over a find of this text."""
    full = [p for p in cands if p.surname]
    pool = full or cands
    if not pool:
        return None
    keys = sorted({p.key for p in pool}, key=len)
    if len(keys) > 1 and not all(_one_edit(keys[0], k) for k in keys[1:]):
        return None
    return sorted(pool, key=lambda p: (not p.stored, -len(p.value)))[0]


def _one_edit(a: str, b: str) -> bool:
    """Two surname keys of 6+ letters one typing error apart ("tremayne", "tremaine"): one person, as the
    masker's own typo rule reads them (R1, CL-06)."""
    if a == b:
        return True
    if min(len(a), len(b)) < 6 or abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        return sum(x != y for x, y in zip(a, b)) == 1
    if len(a) > len(b):
        a, b = b, a
    i = 0
    while i < len(a) and a[i] == b[i]:
        i += 1
    return a[i:] == b[i + 1:]


# ---------------------------------------------------------------------------
# 1. A given name before a known surname
# ---------------------------------------------------------------------------

_MORPH_RE = re.compile(r"(?:ing|ed|ly|ment|ness|tion|sion|ance|ence|ity|ous|ive|able|ible)$")
_ORG_AFTER_RE = re.compile(r"[ \t]*(?:&|\+|and[ \t]+[A-Z])")


def _surname_ok(words: tuple, b: lc.Bundle) -> bool:
    toks = [fold_word(w) for w in words]
    sig = [t for t in toks if t not in lc._PARTICLES_EN]
    if not sig or sum(len(re.sub(r"[^a-z]", "", t)) for t in sig) < 4:
        return False
    return not any(t in b.vocab or t in b.stopwords or t in b.common_words or t in b.places or t in b.months_days
                   or t in b.legal_terms or t in b.roles or t in b.org_generic or t in b.org_suffixes for t in sig)


def given_word_ok(word: str, b: lc.Bundle) -> bool:
    """A capitalised word (or a word in capitals) that can be a given name before a surname: a name word of the
    English rules, not a dictionary word of English (unless it is a first name), not shaped like an English word
    ("-ing", "-ed", "-ly", "-tion"...) unless it is a first name."""
    core = word.rstrip(".")
    letters = sum(c.isalpha() for c in core)
    if letters < 3 or not core[:1].isupper() or "." in core:
        return False
    form = core[:1] + core[1:].lower() if core.isupper() else core
    low = fold_word(form)
    first = low in b.all_first_names
    if not lc.is_name_word(form, b, allow_common=False, allow_place=False):
        return False
    if lc.dictionary_word(low, "en") and not first:
        return False
    if low in b.months_days or low in b.stopwords:
        return False
    return first or not _MORPH_RE.search(low)


def names_before_surname(text: str, persons: list[Person], *, blocked: Callable[[int, int], bool],
                         covered: Callable[[int, int], bool]) -> list[tuple[int, int]]:
    """Spans "Given Surname" where ``Surname`` is the surname of a known person and ``Given`` passes
    :func:`given_word_ok`. ``blocked(s, e)``: the span touches protected text or a company; ``covered(s, e)``: a
    person span already covers it. The surname is matched as written, or in capitals for a name in capitals."""
    b = lc.bundle("en")
    forms: set[str] = set()
    for p in persons:
        if p.surname and _surname_ok(p.surname, b):
            s = " ".join(p.surname)
            forms.add(s)
            forms.add(s.upper())
    if not forms:
        return []
    alt = "|".join(re.escape(f) for f in sorted(forms, key=len, reverse=True))
    rx = re.compile(r"(?<![\w'’\-.@/])([^\W\d_][\w'’\-]*)[ \t]+(?:" + alt + r")(?![\w'’\-@])")
    out: list[tuple[int, int]] = []
    for m in rx.finditer(text):
        word = m.group(1)
        s, e = m.start(1), m.end()
        sur = text[m.end(1):e].strip()
        if word.isupper() != sur.isupper() or (not word.isupper() and sur.isupper()):
            continue
        if not given_word_ok(word, b):
            continue
        after = text[e:e + 40]
        if _ORG_AFTER_RE.match(after):
            continue  # "Quenby Treloar & Co": a firm name
        nxt = re.match(r"[ \t]+([A-Z][\w.]*)", after)
        if nxt and (lc.legal_form(nxt.group(1), b) or fold_word(nxt.group(1).rstrip(".")) in b.org_suffixes):
            continue  # "Treloar Hedges", "Treloar LLP": a company
        if covered(s, e) or blocked(s, e):
            continue
        out.append((s, e))
    return out


# ---------------------------------------------------------------------------
# 2. Initials of a known person
# ---------------------------------------------------------------------------

# Labels of law-firm records and time recording after which initials name a person (SRA and Law Society practice
# notes on attendance notes and file records, LEDES and UTBMS time-entry fields: timekeeper, fee earner).
_INI_LABEL_RE = re.compile(
    r"(?i)\b(?:fee[ \-]?earners?|authors?|supervisors?|supervising|prepared[ \t]+by|requested[ \t]+by|"
    r"approved[ \t]+by|reviewed[ \t]+by|checked[ \t]+by|drafted[ \t]+by|dictated[ \t]+by|typed[ \t]+by|"
    r"handled[ \t]+by|matter[ \t]+(?:handler|partner|owner)|handler|initials|timekeepers?|"
    r"responsible[ \t]+(?:attorney|partner|solicitor|lawyer|person)|billing[ \t]+(?:attorney|partner)|"
    r"(?:attending|instructing)[ \t]+(?:solicitor|lawyer)|staff|typist)"
    r"[ \t]*[:.\-–]?[ \t]*(?:[A-Z]{2,4}[ \t]*[/,&][ \t]*)*$")
_DATE_BEFORE_RE = re.compile(r"(?:^|[ \t|])\d{1,4}[/.\-]\d{1,2}[/.\-]\d{1,4}[ \t|]+$")
_DATE_AFTER_RE = re.compile(r"[ \t|]+\d{1,4}[/.\-]\d{1,2}[/.\-]\d{1,4}(?!\d)")
_HOURS_AFTER_RE = re.compile(r"[ \t|]+\d{1,3}(?:[.,]\d{1,2})?[ \t]*(?:h|hrs?|hours?)?(?:[ \t|]|$)")
_RATE_AFTER_RE = re.compile(r"[ \t|]*[$£€][ \t]?\d")
_BRACKET_RE = re.compile(r"[\w.'’\-][ \t]*\([ \t]*$")
# Abbreviations of English legal and business text that are never propagated as initials (a direct context is
# still needed for them): country and state codes, post-nominals, offices, courts, common business terms.
_COMMON_ABBREV = frozenset("""
    us uk eu un usa uae it ai hr pr ip vat kc qc pc mp jp llp ltd plc inc llc ceo cfo coo cto gp nhs dob id tv ps nb
    am pm ok ny la dc ca et eat ftt cpr pd sra ico dpa dx po adr rta pi cc bcc re fw fwd att attn na tbc tba asap faq
    eea wip cv qb kb ch sc hl hhj dj lj mr mrs ms dr st no co uksc ewca ewhc oj ag sa nv bv ab ad bc ce hq hm
""".split())


def _abbrev(group: str, b: lc.Bundle) -> bool:
    low = group.lower()
    return low in _COMMON_ABBREV or low in b.acronyms or low in b.stopwords or low in lc._US_STATE_CODES \
        or low in b.titles or bool(lc.legal_form(group, b))


def _initials_context(text: str, s: int, e: int) -> bool:
    ls = text.rfind("\n", 0, s) + 1
    le = text.find("\n", e)
    le = len(text) if le < 0 else le
    before, after = text[ls:s], text[e:le]
    if _INI_LABEL_RE.search(before):
        return True
    if _DATE_BEFORE_RE.search(before) or _DATE_AFTER_RE.match(after) or _HOURS_AFTER_RE.match(after) \
            or _RATE_AFTER_RE.match(after):
        return True
    return bool(_BRACKET_RE.search(before)) and bool(re.match(r"[ \t]*\)", after))


def initials_mentions(text: str, persons: list[Person], *,
                      base_context: Callable[[str, int, int], bool]) -> list[tuple[int, int, Optional[Person]]]:
    """Mentions of the initials (2 to 4 capitals) of a known person (None: of two different people, never
    guessed), in an initials context
    (:func:`_initials_context` or ``base_context``, the shared rule of the masker); then the other mentions of the
    same group in this text, outside an all-capital line and between words that are not in capitals, unless the
    group is a common abbreviation."""
    b = lc.bundle("en")
    owners: dict[str, list[Person]] = {}
    for p in persons:
        if not p.surname or not p.firsts:
            continue
        for g in nm._initials_groups(p.value):
            if 2 <= len(g) <= 4:
                owners.setdefault("".join(g).upper(), []).append(p)
    pick = {g: _pick(ps) for g, ps in owners.items()}  # None: two different people (the masker mints a code)
    if not pick:
        return []
    alt = "|".join(sorted(pick, key=len, reverse=True))
    rx = re.compile(r"(?<![\w&/.\-])(" + alt + r")(?![\w&\-]|\.\w)")
    hits = [(m.start(), m.end(), m.group()) for m in rx.finditer(text)]
    sure: set[str] = set()
    out: list[tuple[int, int, Optional[Person]]] = []
    rest = []
    for s, e, g in hits:
        if _initials_context(text, s, e) or base_context(text, s, e):
            sure.add(g)
            out.append((s, e, pick[g]))
        else:
            rest.append((s, e, g))
    for s, e, g in rest:
        if g not in sure or _abbrev(g, b) or pick[g] is None:
            continue
        ls = text.rfind("\n", 0, s) + 1
        le = text.find("\n", e)
        le = len(text) if le < 0 else le
        if not any(c.islower() for c in text[ls:le]):
            continue  # a heading in capitals
        prev = re.search(r"([^\W\d_]+)[^\w]*$", text[ls:s])
        nxt = re.match(r"[^\w]*([^\W\d_]+)", text[e:le])
        if (prev and prev.group(1).isupper() and len(prev.group(1)) > 1 and prev.group(1) not in sure) or \
                (nxt and nxt.group(1).isupper() and len(nxt.group(1)) > 1 and nxt.group(1) not in pick):
            continue  # a run of capitals: a code or a heading
        out.append((s, e, pick[g]))
    return out


# ---------------------------------------------------------------------------
# 3. A known first name in lower case in an informal message
# ---------------------------------------------------------------------------

_HEADER_NAME_RE = re.compile(r"(?im)^[ \t>]*(?:from|to|cc|bcc|reply-to|sender)[ \t]*:[ \t]*")
_SUBJECT_RE = re.compile(r"(?im)^[ \t>]*(?:subject|re)[ \t]*:[ \t]*(?:(?:re|fwd?|fw)[ \t]*:[ \t]*)*")


def _casual_zones(text: str) -> list[tuple[int, int]]:
    """Parts of ``text`` written informally: a paragraph (lines between blank lines) whose first line starts with
    a lower-case letter, after any quote marks; the value of a "Subject:" line that starts in lower case."""
    zones: list[tuple[int, int]] = []
    pos, start, first = 0, -1, ""
    for line in text.splitlines(keepends=True):
        if line.strip(" \t\r\n>"):
            if start < 0:
                start, first = pos, line.lstrip(" \t>")
        elif start >= 0:
            if first[:1].islower():
                zones.append((start, pos))
            start = -1
        pos += len(line)
    if start >= 0 and first[:1].islower():
        zones.append((start, pos))
    for m in _SUBJECT_RE.finditer(text):
        le = text.find("\n", m.end())
        le = len(text) if le < 0 else le
        if text[m.end():m.end() + 1].islower():
            zones.append((m.end(), le))
    return zones


def _header_display_name(text: str, s: int, e: int) -> bool:
    """``text[s:e]`` is the display name of an e-mail header ("From: fergal <f.q@example.test>")."""
    ls = text.rfind("\n", 0, s) + 1
    head = _HEADER_NAME_RE.match(text, ls)
    if head is None or not re.fullmatch(r"[\w'’\- \t]*", text[head.end():s]):
        return False
    return bool(re.match(r"[\w'’\- \t]*<[^<>\s]+@", text[e:e + 120]))


def lowercase_mentions(text: str, persons: list[Person], *,
                       common_ok: Callable[[str, int, int, str], bool],
                       is_common: Callable[[str], bool]) -> list[tuple[int, int, Optional[Person]]]:
    """Known first names (3+ letters, also the diminutives of the nickname table) written in lower case in an
    informal part of the text, or as the display name of an e-mail header. A first name that is also an English
    word ("rose", "mark") must read as a name there (``common_ok``, the masker's chat rule); a function word
    ("will", "may") and a chat abbreviation never count. None as the person: the first name of two different
    known people (the masker gives the mention its own code, never one of theirs)."""
    b = lc.bundle("en")
    owners: dict[str, list[tuple[Person, bool]]] = {}
    for p in persons:
        if not p.firsts:
            continue
        f = p.firsts[0]
        if "-" in f or len(f) < 3:
            continue
        owners.setdefault(f, []).append((p, True))
        for short in b.nicknames.get(f, ()):
            if len(short) >= 3:
                owners.setdefault(short, []).append((p, False))
    pick: dict[str, Optional[Person]] = {}
    for tok, lst in owners.items():
        if tok in b.stopwords or tok in b.months_days or tok in b.greetings or tok in b.titles:
            continue
        exact = [p for p, ex in lst if ex]
        who = _pick(exact) if exact else None
        if who is None and not exact:
            who = _pick([p for p, _ in lst])
        pick[tok] = who
    if not pick:
        return []
    zones = _casual_zones(text)
    alt = "|".join(re.escape(t) for t in sorted(pick, key=len, reverse=True))
    rx = re.compile(r"(?<![\w'’@./\-])(" + alt + r")(?![\w@\-]|['’][^\Ws]|\.\w)")
    out: list[tuple[int, int, Optional[Person]]] = []
    for m in rx.finditer(text):
        s, e, tok = m.start(), m.end(), m.group()
        header = _header_display_name(text, s, e)
        if not header and not any(zs <= s and e <= ze for zs, ze in zones):
            continue
        if not header and is_common(tok) and not common_ok(text, s, e, tok):
            continue
        out.append((s, e, pick[tok]))
    return out
