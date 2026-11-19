"""v0.4.5 round 2 (English only): organisation names, their legal form and head words, and contract words that are
not organisations.

Every function here runs only for a text read as English: the English rules of ``locale`` call
:func:`rule_sector_heads` and :func:`drop_contract_terms`, ``names.refine_rule_spans`` calls :func:`cover_form_end`
and :func:`extension_head` only when its language is "en", and the masker calls :class:`DefinedTerms` and
:func:`state_not_person` only when ``lang == "en"``. French text never reaches this module, so French output does not
move.

1. Legal forms that join the masked name (:func:`cover_form_end`). Since v0.3 the legal form stays readable
   ("COMPANY_A Ltd"). That is right for the forms that every common-law register uses and that say nothing about
   the company (Ltd, Limited, plc, LLC, LLP, LP, Inc, Corp, Corporation, Co, PLLC). A form that only one
   jurisdiction or one profession uses narrows the company down: the Irish forms of the Companies Act 2014 (DAC,
   CLG, UC, ULC, PUC, PULC, ICAV, Teoranta), the Welsh "Cyf", the UK CIC and CIO, the US professional and state
   forms (P.C., P.A., Chtd., PBC, LLLP, L3C, RLLP, N.A., F.S.B.), the Scottish firm suffix "WS" (Writers to the
   Signet) and "Company" written out as the last word of a name. Source: the ISO 20275 Entity Legal Forms code
   list (GLEIF) for Ireland, the United Kingdom and the US states; Companies House and CRO naming rules. These forms
   are masked with the name ("COMPANY_A" for "Kilbarron Data Systems DAC").
2. Sector head nouns (:data:`HEAD_PHRASES`): an organisation with no legal form often ends with the noun of its
   trade ("... Surveyors", "... Credit Union", "... Physical Therapy & Rehab", "... Funeral Directors"). Source: the
   industry titles of NAICS 2022 (US) and UK SIC 2007, and the names the regulators give to regulated bodies (FCA
   register: credit union, building society, friendly society; Charity Commission and OSCR: sanctuary, hospice;
   Bar Standards Board: chambers). A capitalised phrase that ends with such a head and holds a word that is not a
   dictionary word is an organisation (:func:`rule_sector_heads`); a company span the rules found already runs to
   the end of such a head (:func:`extension_head`).
3. Contract words that are not organisations (:class:`DefinedTerms`, :func:`drop_contract_terms`): a quoted
   capitalised term introduced by a definition pattern ('(the "Closing")', '("Holder")', 'hereinafter "X"',
   '"X" means') is a defined term of the contract and stays readable, unless its words repeat words of the party
   name it follows (then it is that party's short name). The role and deal words of US and UK contracts stay
   readable too: the parties of a negotiable instrument (Uniform Commercial Code Article 3: maker, holder, payee,
   drawer, drawee, indorser), of a secured transaction (Article 9: debtor, secured party, obligor) and the deal
   terms of an asset or share purchase (closing, closing date, purchase price, purchased assets, excluded assets,
   assumed liabilities, excluded liabilities, effective date).
4. The 50 US state names (and the District of Columbia) are never a person on their own (:func:`state_not_person`):
   "Tampa, Florida", "Florida law", "a Texas corporation". A person span that opens with a state name followed by a
   common noun ("Florida Department ...") is a public body, not a person.
5. Company names and places: a company named after a county keeps its whole name (:func:`county_led`), and a
   one-word short form of a known company right before "County" names the county, not the company
   (:func:`place_after_short_form`). Two company readings that cross on one line are one name
   (:func:`join_crossing_orgs`).

All patterns are linear (literal alternations, bounded windows); no pattern can blow up on a long text.
"""
from __future__ import annotations

import re
from functools import lru_cache
from typing import Iterable, Optional

from .normalize import fold_word

# ---------------------------------------------------------------------------------------------------- 1. legal forms
#: Folded keys (dots and spaces removed) of the English legal forms that are masked with the name. Not here: the
#: forms that stay readable (ltd, limited, plc, llc, llp, lp, inc, incorporated, corp, corporation, co, pllc) and
#: every non-English form.
COVERED_FORMS = frozenset({
    # Ireland (Companies Act 2014; ISO 20275 IE)
    "dac", "clg", "uc", "ulc", "puc", "pulc", "icav", "teoranta",
    # Wales and the UK (Companies Act 2006 s.58-59; CIC Regulations 2005; Charities Act 2011 CIO)
    "cyf", "cyfyngedig", "cic", "cio", "ccc",
    # EU (Regulation 2157/2001 art. 11)
    "se",
    # United States (state business entity statutes; OCC and OTS bank names)
    "pc", "pa", "chtd", "pbc", "lllp", "l3c", "rllp", "na", "fsb",
    # Scotland: the post-nominal of the Society of Writers to His Majesty's Signet, used as a firm suffix
    "ws",
    # the written-out word at the end of a name ("Redwater Title Insurance Company")
    "company", "companies",
})
#: Spelled-out forms masked with the name when they follow it directly (no comma): the folded words.
COVERED_SPELLED = (
    ("public", "unlimited", "company"), ("designated", "activity", "company"), ("unlimited", "company"),
    ("company", "limited", "by", "guarantee"), ("community", "interest", "company"),
    ("charitable", "incorporated", "organisation"), ("charitable", "incorporated", "organization"),
    ("building", "society"), ("friendly", "society"), ("community", "benefit", "society"),
    ("co-operative", "society"), ("cooperative", "society"), ("professional", "corporation"),
    ("professional", "association"), ("benefit", "corporation"), ("public", "benefit", "corporation"),
    ("credit", "union"), ("federal", "credit", "union"), ("savings", "and", "loan", "association"),
    ("savings", "bank"), ("national", "association"),
)
_FORM_TOKEN_RE = re.compile(r"[^\W\d_][\w\-]*(?:\.[^\W\d_]{1,2})*\.?|&")
_GAP_RE = re.compile(r"[   ]{1,2}|,[   ]{1,2}")


def _key(tok: str) -> str:
    return fold_word(tok).replace(".", "")


def _letters_ok(tok: str) -> bool:
    """A form written in capitals, with dots, or capitalised; a two-letter form only in capitals or with dots
    ("PC", "P.C.", never "pc" or "Pa")."""
    core = tok.rstrip(".")
    letters = [c for c in core if c.isalpha()]
    if not letters or not letters[0].isupper():
        return False
    if len(letters) <= 2 and "." not in tok and not all(c.isupper() for c in letters):
        return False
    return True


def cover_form_end(text: str, end: int) -> Optional[int]:
    """End of a covered legal form written right after a company name that ends at ``end`` (same line), or None.

    "X DAC", "X, P.C.", "X WS", "X Company", "X Building Society", "X Federal Credit Union". A comma may come before
    an abbreviated form ("Hartwell Ossory, P.C."), never before a word form ("X, Company representative"). The form
    must end the name: a capitalised word right after it (not a legal form) means the form word is part of a longer
    phrase, and nothing is covered."""
    m = _GAP_RE.match(text, end)
    if m is None:
        return None
    comma = "," in m.group()
    pos = m.end()
    t = _FORM_TOKEN_RE.match(text, pos)
    if t is None:
        return None
    tok = t.group()
    # spelled-out forms first (longest first)
    words: list[tuple[str, int]] = []
    p = pos
    for _ in range(4):
        w = _FORM_TOKEN_RE.match(text, p)
        if w is None:
            break
        words.append((fold_word(w.group().rstrip(".")), w.end() - (1 if w.group().endswith(".") else 0)))
        g = re.compile(r"[   ]{1,2}").match(text, w.end())
        if g is None:
            break
        p = g.end()
    if not comma and tok[:1].isupper():
        for phrase in sorted(COVERED_SPELLED, key=len, reverse=True):
            n = len(phrase)
            if len(words) >= n and tuple(w for w, _ in words[:n]) == phrase:
                e = words[n - 1][1]
                return e if _ends_name(text, e) else None
    key = _key(tok)
    if key not in COVERED_FORMS or not _letters_ok(tok):
        return None
    word_form = key in ("company", "companies")
    if word_form and comma:
        return None
    e = t.end()
    if tok.endswith(".") and not ("." in tok[:-1] or key in ("chtd",)):
        e -= 1  # "X Company." : the dot ends the sentence
    return e if _ends_name(text, e) else None


def _ends_name(text: str, e: int) -> bool:
    """No capitalised word follows on the same line (one or two spaces): "X Company Limited" or "X DAC Group" are
    longer names the other rules read; a lower-case word, a comma, a bracket or a line end is fine."""
    m = re.compile(r"[   ]{1,2}([^\W\d_][\w\-]*)").match(text, e)
    if m is None:
        return True
    w = m.group(1)
    return not w[0].isupper() or _key(w) in ("ltd", "limited", "plc", "llc", "inc")


# ---------------------------------------------------------------------------------------------- 2. sector head nouns
#: Head phrases (folded words) that end an organisation name. Single words first, then phrases. A phrase is matched
#: on capitalised words; "&" or "and" may join two heads ("Physical Therapy & Rehab").
HEAD_PHRASES: tuple[tuple[str, ...], ...] = tuple(tuple(p.split()) for p in (
    # property, land and professional services (NAICS 5413, 5312; UK SIC 68, 69, 71)
    "surveyors", "chartered surveyors", "valuers", "auctioneers", "conveyancers", "estate agents", "letting agents",
    "lettings", "realtors", "appraisals", "appraisers", "escrow", "title", "barristers", "chambers", "notaries",
    "accountancy", "bookkeeping", "actuaries", "underwriters", "insurers", "brokerage",
    # health and care (NAICS 621-623; UK SIC 86-88)
    "practice", "medical practice", "dental practice", "veterinary practice", "surgery", "medical centre",
    "health centre", "physiotherapy", "physical therapy", "occupational therapy", "speech therapy", "therapy",
    "rehab", "rehabilitation", "chiropractic", "orthopaedics", "orthopedics", "imaging", "radiology", "pathology",
    "pharmacy", "chemists", "opticians", "optometry", "dentistry", "veterinary", "vets", "hospice", "care",
    "home care", "urgent care", "nursing home", "care home",
    # finance (NAICS 522; FCA register)
    "credit union", "thrift & loan", "thrift and loan", "savings & loan", "savings and loan", "mortgages",
    "lending", "loans", "finance",
    # trades and local services (NAICS 23, 56, 81; UK SIC 43, 81, 96)
    "roofing", "plumbing", "glazing", "joinery", "carpentry", "scaffolding", "landscaping", "haulage", "removals",
    "builders", "upholstery", "cleaning", "catering", "garage", "autos", "tyres", "couriers", "taxis",
    "tree care", "lawn care", "pest control", "funeral directors", "funeral home", "undertakers", "florists",
    "kennels", "nursery", "nurseries", "stables",
    # charities and member bodies (Charity Commission, OSCR, FCA mutuals)
    "sanctuary", "society", "association", "guild", "club", "mutual",
))
_HEAD_FIRST: dict[str, list[tuple[str, ...]]] = {}
for _p in sorted(HEAD_PHRASES, key=len, reverse=True):
    _HEAD_FIRST.setdefault(_p[0], []).append(_p)
#: Last words of the head phrases: a company span the rules found runs over them (extension only).
_EXTENSION_HEADS = frozenset(p[-1] for p in HEAD_PHRASES) | frozenset({"union", "loan", "directors", "home"})
#: Heads that may only extend a found name, never make one: too often a surname, a room or a common noun alone.
_EXTEND_ONLY = frozenset({"title", "care", "finance", "club", "society", "association", "mutual", "therapy",
                          "lending", "loans", "imaging", "garage", "nursery", "chambers"})


#: Words that qualify a trade and name nobody ("Chartered Surveyors", "Licensed Conveyancers", "Registered Nursing
#: Home"): professional titles of the regulators, not a name word.
_QUALIFIERS = frozenset({
    "chartered", "certified", "licensed", "registered", "qualified", "accredited", "approved", "authorised",
    "authorized", "professional", "independent", "local", "family", "general", "private", "public", "national",
    "regional", "county", "district", "community", "mobile", "emergency", "residential", "commercial",
    "domestic", "specialist", "consultant", "senior", "junior", "associate", "royal", "federal", "state",
})


def extension_head(low: str) -> bool:
    """``low`` (folded) is the last word of a sector head: a company span the rules found may run over it."""
    return low in _EXTENSION_HEADS


def _head_at(run, i: int) -> int:
    """Number of tokens of the head phrase that starts at ``run[i]`` (capitalised words, "&" inside), or 0."""
    t = run[i]
    if not t.cap or t.amp or t.comma or t.newline or t.column:
        return 0
    for phrase in _HEAD_FIRST.get(t.low, ()):
        n = len(phrase)
        if i + n > len(run):
            continue
        ok = True
        for k in range(1, n):
            x = run[i + k]
            if x.comma or x.newline or x.column:
                ok = False
                break
            if phrase[k] == "&":
                if not x.amp:
                    ok = False
                    break
            elif x.low != phrase[k] or not (x.cap or x.low == "and"):
                ok = False
                break
        if ok:
            return n
    return 0


def rule_sector_heads(rules, run) -> None:
    """English rule: capitalised name words, then a sector head phrase that ends the name ("Calder Vale Surveyors",
    "Westbury Thrift & Loan", "Penhallow Tree Care", "Ardlow Physical Therapy & Rehab"). The name words follow the
    walk of the suffix rule (at most four, no comma, line break or column gap, no title or role word); one of them
    must be a word that is not a dictionary word (a coined name, a surname or a place name), and the phrase is not a
    job title, a document title or a clause heading (``rules.suffix_not_a_name``)."""
    n = len(run)
    b = rules.b
    i = 1
    while i < n:
        width = _head_at(run, i)
        if not width or (width == 1 and run[i].low in _EXTEND_ONLY):
            i += 1
            continue
        e = i + width - 1
        # "& Rehab", "and Rehabilitation": a second head joined to the first
        if e + 2 < n and (run[e + 1].amp or run[e + 1].low == "and") and not run[e + 1].comma \
                and not run[e + 2].comma and not run[e + 2].newline:
            w2 = _head_at(run, e + 2)
            if w2:
                e = e + 1 + w2
        if e + 1 < n and run[e + 1].cap and not (run[e + 1].comma or run[e + 1].newline or run[e + 1].column) \
                and not rules.form(run[e + 1]) and _head_at(run, e + 1) == 0:
            i += 1  # the head word goes on into a longer phrase ("Practice Direction", "Surgery Hours")
            continue
        k = i - 1
        words = 0
        while k >= 0 and words < 4:
            w = run[k]
            if run[k + 1].comma or run[k + 1].column or run[k + 1].newline:
                break
            if w.amp or (w.low == "and" and not w.cap):
                if k - 1 >= 0 and run[k - 1].cap and rules.org_word(run[k - 1]):
                    k -= 1
                    continue
                break
            if _head_at(run, k):
                break  # "Royal Institution of Chartered Surveyors": the head phrase is not a name word
            if not w.cap or not rules.org_word(w) or rules.title(w) or w.low in b.titles \
                    or (w.low in b.stopwords and w.low not in b.org_generic):
                break
            if (w.low in b.roles or w.low in b.legal_terms) and not w.upper:
                break
            words += 1
            k -= 1
        s = k + 1
        while s < i and not run[s].cap:
            s += 1
        if s >= i:
            i += 1
            continue
        heads = [run[j] for j in range(s, i) if run[j].cap and not run[j].amp]
        strong = [h for h in heads if h.low not in _QUALIFIERS and (
            rules.distinctive(h) or h.low in b.common_words or h.low in b.places
            or (h.low in b.all_first_names and h.low not in b.vocab))]
        if not strong or all(h.low in b.places for h in strong) and len(heads) == len(strong) == 1 \
                and run[i].low in ("society", "association", "club"):
            i += 1
            continue
        if rules.suffix_not_a_name(run, s, i):
            i += 1
            continue
        rules.add(run[s], run[e], "ORG", 4, "sector_head")
        i = e + 1


# ------------------------------------------------------------------------------------- 3. defined terms of contracts
#: Role and deal words of contracts that stay readable even where the text does not define them (UCC Articles 3
#: and 9; the deal terms of an asset or share purchase agreement). Folded phrases.
CONTRACT_TERMS = frozenset({
    "holder", "holders", "maker", "makers", "payee", "payees", "payor", "payer", "drawer", "drawee", "indorser",
    "endorser", "indorsee", "obligor", "obligors", "obligee", "secured party", "guarantor", "guarantors",
    "closing", "closing date", "closing statement", "purchase price", "purchased assets", "excluded assets",
    "assumed liabilities", "excluded liabilities", "effective date", "maturity date", "escrow agent",
    "escrow holder", "transferred assets", "acquired assets", "sale shares", "completion", "completion date",
    "consideration", "deposit", "earn-out", "earnout", "buyer", "seller", "purchaser", "vendor", "borrower",
    "lender", "landlord", "tenant", "licensor", "licensee", "assignor", "assignee", "trustor", "beneficiary",
    "trustee", "grantor", "grantee", "mortgagor", "mortgagee", "member", "members", "manager", "managers",
})
# Definition patterns: '(the "X")', '("X")', '(each a "X")', '(together, the "X")', '(collectively, the "X")',
# '(hereinafter "X")', '(hereinafter referred to as the "X")', 'the "X"', '"X" means', '"X" shall mean'.
_QUOTE_OPEN = "\"“'‘"
_TERM = r"(?P<q>[\"“'‘])(?P<t>[A-Z][\w&'’\-]*(?:[  ][A-Za-z&][\w&'’\-]*){0,5})[\"”'’]"
_DEF_BRACKET_RE = re.compile(
    r"\([  ]*(?:(?:each|any|either|together|collectively|jointly|severally|individually|all)"
    r"(?:[  ]+(?:and|or|with|of|them|the|such|other)){0,3}[  ]*,?[  ]*)?"
    r"(?:(?i:hereinafter|hereafter)(?:[  ]+(?i:referred[  ]+to[  ]+as|called|known[  ]+as))?"
    r"[  ]*,?[  ]*)?(?:(?:the|a|an|this|each|any)[  ]+)?" + _TERM)
_DEF_MEANS_RE = re.compile(r"(?:^|(?<=[\n.;:(]))[ \t ]*(?:\d+(?:\.\d+)*[ \t]+)?" + _TERM +
                           r"[  ]+(?:means|shall[  ]+mean|has[  ]+the[  ]+meaning|"
                           r"includes|shall[  ]+have[  ]+the[  ]+meaning)\b")
_WORD_RE = re.compile(r"[^\W\d_][\w'’\-]*")
_SENT_STOP_RE = re.compile(r"[.;:!?\n]\s|\n")
_SMALL = frozenset({"the", "a", "an", "of", "and", "or", "&", "for", "to", "in", "on", "at", "by", "with"})


def _party_words(text: str, start: int) -> set[str]:
    """Folded capitalised words of the clause before a definition at ``start`` (back to the previous sentence end,
    a semicolon or the previous definition, at most 200 characters)."""
    lo = max(0, start - 200)
    seg = text[lo:start]
    cut = max(seg.rfind(". "), seg.rfind(";"), seg.rfind("\n"), seg.rfind(")"))
    if cut >= 0:
        seg = seg[cut + 1:]
    return {fold_word(w) for w in _WORD_RE.findall(seg) if w[0].isupper()}


class DefinedTerms:
    """The defined terms of one English text, folded: the quoted terms a definition pattern introduces and that do
    not repeat a word of the party name they follow."""

    def __init__(self, text: str):
        terms: set[str] = set()
        if any(q in text for q in _QUOTE_OPEN):
            for rx in (_DEF_BRACKET_RE, _DEF_MEANS_RE):
                for m in rx.finditer(text):
                    term = m.group("t")
                    words = [fold_word(w) for w in _WORD_RE.findall(term)]
                    if not words:
                        continue
                    if rx is _DEF_BRACKET_RE:
                        party = _party_words(text, m.start())
                        sig = [w for w in words if w not in _SMALL and len(w) >= 3]
                        if any(w in party for w in sig):
                            continue  # 'Brightwater Capital ("Brightwater")': the short name of that party
                    terms.add(" ".join(words))
        self.terms = frozenset(terms)

    def covers(self, surface: str) -> bool:
        """``surface`` (a name candidate, "the" before it allowed) is a defined term of this text or a contract role
        or deal word."""
        words = [fold_word(w) for w in _WORD_RE.findall(surface)]
        while words and words[0] in ("the", "a", "an", "this", "such"):
            words = words[1:]
        if not words:
            return False
        key = " ".join(words)
        return key in self.terms or key in CONTRACT_TERMS


_NEXT_CAP_RE = re.compile(r"[ \u00a0][A-Z][\w'’\-]*")
_STRONG_RULES = frozenset({"legal_form", "legal_form_after", "partnership", "field", "domain", "domain_form",
                           "acronym", "party_definition"})


def drop_contract_terms(text: str, spans: list, title_before, vocab_word=None) -> list:
    """The English rule spans (``names.RuleSpan``) without the company and person readings of a defined term or a
    contract word ("at Closing", "Holder's account", "Purchased Assets"). A span found by a strong company rule (a
    legal form, a partnership, a form field, a domain) stays; a person span after a civility title stays ("Mr
    Holder"). ``title_before(text, start)`` tells whether a title stands right before ``start``."""
    if not spans:
        return spans
    dt = None
    out = []
    for sp in spans:
        if sp.kind == "PERSON" and vocab_word is not None and (
                state_not_person(text[sp.start:sp.end], vocab_word)
                or (_state_prefix([fold_word(w) for w in _WORD_RE.findall(text[sp.start:sp.end])])
                    and _NEXT_CAP_RE.match(text, sp.end))):
            continue  # "Florida law", "the Georgia Secured Records Registry": a state, not a person
        if sp.kind in ("ORG", "PERSON") and sp.rule not in _STRONG_RULES:
            if dt is None:
                dt = DefinedTerms(text)
            if dt.covers(text[sp.start:sp.end]) and not (sp.kind == "PERSON" and title_before(text, sp.start)):
                continue
        out.append(sp)
    return out


# ------------------------------------------------------------------------------------------------- 4. US state names
US_STATES = frozenset({
    "alabama", "alaska", "arizona", "arkansas", "california", "colorado", "connecticut", "delaware", "florida",
    "georgia", "hawaii", "idaho", "illinois", "indiana", "iowa", "kansas", "kentucky", "louisiana", "maine",
    "maryland", "massachusetts", "michigan", "minnesota", "mississippi", "missouri", "montana", "nebraska", "nevada",
    "new hampshire", "new jersey", "new mexico", "new york", "north carolina", "north dakota", "ohio", "oklahoma",
    "oregon", "pennsylvania", "rhode island", "south carolina", "south dakota", "tennessee", "texas", "utah",
    "vermont", "virginia", "washington", "west virginia", "wisconsin", "wyoming", "district of columbia",
})


def _state_prefix(words: list[str]) -> int:
    for n in (3, 2, 1):
        if len(words) >= n and " ".join(words[:n]) in US_STATES:
            return n
    return 0


def state_not_person(surface: str, vocab_word) -> bool:
    """True when the person reading ``surface`` is a US state: the state name alone ("Florida", "NEW MEXICO"), or a
    state name followed by a common word that is no surname ("Florida Secured Transaction Registry", "Texas
    Workforce Commission"). ``vocab_word(folded)`` tells whether a word is a plain dictionary word (not a surname,
    not a first name). "Georgia Whitcombe" or "Virginia Ashby" stay persons."""
    words = [fold_word(w) for w in _WORD_RE.findall(surface)]
    n = _state_prefix(words)
    if not n:
        return False
    rest = words[n:]
    # a given name, at most a middle name and a surname follow a state-like given name ("Georgia Mae Whitcombe");
    # three or more words, or a dictionary word, make a public body ("Florida Secured Transaction Registry")
    return not rest or len(rest) >= 3 or any(vocab_word(w) for w in rest)


@lru_cache(maxsize=1)
def _states_re() -> "re.Pattern[str]":
    alt = "|".join(sorted((re.escape(s).replace("\\ ", "[  ]") for s in US_STATES), key=len, reverse=True))
    return re.compile(r"(?i)(?<![\w\-])(?:" + alt + r")(?![\w\-])")


def iter_states(text: str) -> Iterable[tuple[int, int]]:
    for m in _states_re().finditer(text):
        yield m.start(), m.end()


_COUNTY_LED_RE = re.compile(r"(?:[A-Z][\w'’\-]*[  ]){1,3}(?:County|Parish|Borough)[  ](?=[A-Z])")


def county_led(text: str, s: int, e: int, rule: str) -> bool:
    """A company named after a county ("Harlan Ridge County Mutual Insurance Company", "Marlow County Federal Credit
    Union"; Texas Insurance Code ch. 912 county mutual insurance companies): the county words open the span and
    capitalised company words follow up to a legal form or a sector head. The county name alone stays a place."""
    if rule not in ("legal_form", "sector_head"):
        return False
    m = _COUNTY_LED_RE.match(text, s, e)
    return m is not None and len(_WORD_RE.findall(text[m.end():e])) >= 2


_PLACE_NOUN_AFTER_RE = re.compile(r"[  ](?:County|COUNTY|Parish|PARISH|Borough|BOROUGH|Township|TOWNSHIP)\b")


def place_after_short_form(text: str, s: int, e: int) -> bool:
    """A one-word mention of a known company that is the name of a county or borough here ("Sarasota County",
    "in and for Kestrel County"): a company named after a place ("Kestrel Bay Canvas") shares its first word with
    the place, and the place noun right after it shows the place."""
    if not _WORD_RE.fullmatch(text, s, e):
        return False
    return _PLACE_NOUN_AFTER_RE.match(text, e) is not None


def join_crossing_orgs(text: str, spans: list, make) -> list:
    """Two company spans that cross on one line ("Cheviot & Tweed Building Society" and "Tweed Building Society of
    Berwick") are one name: the union replaces both, so that no part of the name is left readable between two
    readings. Only when one of them comes from a strong company rule (a legal form, a partnership). ``make(s, e,
    prio, rule)`` builds the new span. One sweep over the company spans sorted by start."""
    orgs = sorted((sp for sp in spans if sp.kind == "ORG"), key=lambda x: (x.start, x.end))
    if len(orgs) < 2:
        return spans
    drop: set[int] = set()
    joined = []
    cur = orgs[0]
    for sp in orgs[1:]:
        if cur.start < sp.start < cur.end < sp.end and "\n" not in text[cur.start:sp.end] \
                and (cur.rule in _STRONG_RULES or sp.rule in _STRONG_RULES):
            rule = cur.rule if cur.rule in _STRONG_RULES else sp.rule
            drop.update((id(cur), id(sp)))
            if joined and joined[-1] is cur:
                joined.pop()
            cur = make(cur.start, sp.end, max(cur.priority, sp.priority), rule)
            joined.append(cur)
        elif sp.end > cur.end:
            cur = sp
    if not joined:
        return spans
    return [sp for sp in spans if id(sp) not in drop] + joined
