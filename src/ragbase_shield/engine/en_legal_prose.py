"""Round 3 of 0.4.5 (legal lane): people and private bodies in the legal prose of courts and EU institutions.
English texts only.

The masker calls :func:`rule_spans` from ``Masker._en_r2_rule_names`` (one hook), only for a text read as English,
so a French output stays byte for byte the same. The forms come from the public writing style of the judgments of
the European Court of Human Rights (the Court's anonymisation practice: Rule 47 § 4 and Rule 33 of the Rules of
Court, "Mr A.B.", "Ms C.", a given name and the initial of the surname; the composition of the Court; the
applicant defined in brackets), of the courts of the United Kingdom (persons named by their capital initials,
"DM", "GL") and of the EU courts (parties named by initials). Every example in this file is invented.

People (kind PERSON):
1. A courtesy title before initials only: "Mr A.B.", "Ms C.", "Mrs Kh.Yu.", "Mr F.Ö.", "Dr C-G.E.", "Mr J",
   "Miss M"; initials glued to the surname ("Mr M.Fischbach"). The title stays readable. "Mr A. Smith" is left to
   the title rule (initials and a surname).
2. A given name, or a title and a name, then the initial of the surname: "Ms Zalina B.", "Ruslan Kh.".
3. Initials alone in a person place: after a word for a person or a relative ("a witness, A.K.,", "his brother
   A.K.", "a friend, B.,"), before a verb of what a person says or does ("A.K. stated", "DM telephoned"), with a
   possessive ("A.K.'s statement", "M.'s injuries"), in a list with such a person, and every other use in the text
   of a group of initials that this text gives to a person. A dotted abbreviation of English prose ("U.S.",
   "e.g.", "Ph.D.", "S.A."), a known acronym, a group used after "the", a lettered heading ("B. The facts") and a
   party of a cited case ("R. v. Smith") are never a person.
4. A name in apposition to a word for a person or a relative ("his brother, Hüseyin Kaya,", "a neighbour, Ivana
   Petrović", "a witness called Brannick"); after a plural word, the names of the list ("his children, Ayla,
   Deniz and Umut").
5. The names that the opening paragraph defines as the applicant or the applicants: "by a Ruritanian national,
   Tavrek Olminsky ("the applicant")", "by Ayla Kaya, Deniz Kaya and Umut Kaya ("the applicants")".
6. The members of the Court in the composition paragraph: "sitting as a Chamber composed of: <name>, President,
   <name>, <name>, judges, and <name>, Section Registrar".
Bodies (kind ORG):
7. An applicant company, association or party defined in brackets: "<name> ("the applicant company")".
8. A firm of solicitors named as the representative: "represented by <firm>, solicitors in London", "Ms X of
   <firm>, a solicitor practising in Leeds".
9. A private organisation named after its kind: "an illegal armed organisation, the <name> (the <name>)",
   "membership of the <ACRONYM>", "the company <name>", "the newspaper <name>", "<name>, a non-governmental
   organisation", and the acronym that the text declares for it. A public body (ministry, office, agency, board,
   police, army, court) is never one of them.

All patterns are linear: literal alternations and bounded repeats, no nested quantifier on the same characters.
Each rule runs only when its cue is in the text.
"""
from __future__ import annotations

import re
from functools import lru_cache
from typing import Optional

from . import locale as lc
from .normalize import fold_word

__all__ = ["rule_spans", "person_spans"]

_SP = "[ \u00a0\uf020]"  # \uf020: a space of some PDF exports
# A name word: a capital (any alphabet of Latin script with its accents), then letters, apostrophes and hyphens.
_WORD = r"[^\W\d_][\w'’\-‐‑]*"
_COURTESY = r"(?:Mr|Mrs|Ms|Mx|Miss|Messrs|Mme|Mlle|Dr|Prof)"
_COURTESY_LOW = frozenset({"mr", "mrs", "ms", "mx", "miss", "messrs", "mme", "mlle", "dr", "prof"})
_HYPHENS = "-‐‑"


@lru_cache(maxsize=1)
def _bundle():
    return lc.bundle("en")


def _low(word: str) -> str:
    return fold_word(word).lower()


def _english_word(word: str) -> bool:
    """An ordinary English word: the public dictionary or the Shield English lists (first names left out)."""
    from . import en_cross_guard  # local: en_cross_guard imports locale
    from . import en_people_r2 as enr2

    low = _low(word)
    return en_cross_guard.dictionary_word(low) or enr2._english_word(low, _bundle())


def _possessive_before(text: str, s: int) -> bool:
    """The word right before ``s`` is a possessive ("the tenant's EIN"): the group belongs to that person, it is
    not that person."""
    i = s
    while i > 0 and text[i - 1] in " \u00a0":
        i -= 1
    return text[max(0, i - 2):i] in ("'s", "’s") or text[max(0, i - 1):i] in ("'", "’")


def _word_before(text: str, s: int) -> tuple[str, int]:
    """The word right before ``s`` (spaces and one comma between), folded, and its start; ("", s) when none."""
    i = s
    while i > 0 and text[i - 1] in " \u00a0":
        i -= 1
    if i > 0 and text[i - 1] == ",":
        i -= 1
        while i > 0 and text[i - 1] in " \u00a0":
            i -= 1
    k = i
    while k > 0 and (text[k - 1].isalpha() or text[k - 1] in "-'’"):
        k -= 1
    w = text[k:i]
    if w.endswith(("'s", "’s")):
        w = w[:-2]
    return _low(w), k


_AFTER_WORD_RE = re.compile(_SP + r"{1,2}(" + _WORD + r")")


def _word_after(text: str, e: int) -> str:
    """The word right after ``e`` on the same line (spaces between), as written; "" when none."""
    m = _AFTER_WORD_RE.match(text, e)
    return m.group(1) if m else ""


def _name_like_next(word: str) -> bool:
    """``word`` after initials goes on with the name ("Mr A. Smith"): a capitalised word that is no English word."""
    return bool(word) and word[:1].isupper() and not word.isupper() and not _english_word(word)


def _line_start(text: str, s: int) -> bool:
    """``s`` is the first word of its line (a heading, a list item), with list marks or spaces before."""
    i = s
    while i > 0 and text[i - 1] in " \t\u00a0(•-*":
        i -= 1
    return i == 0 or text[i - 1] in "\r\n"


# ---------------------------------------------------------------------------
# Word lists
# ---------------------------------------------------------------------------

# Dotted abbreviations of English and legal prose that are never a person, as written (style guides of the EU
# Publications Office and of the Court; Latin, degree and title abbreviations; legal forms with full stops).
_NOT_INITIALS = frozenset("""
    U.S. U.K. E.U. U.N. U.S.A. U.S.S.R. U.A.E. N.B. P.S. A.D. B.C. A.M. P.M. I.D. C.E. E.E.C. E.C. E.C.S.C. O.J.
    N.A.T.O. S.A. N.V. B.V. S.p.A. S.r.l. S.A.R.L. S.R.L. S.A.S. S.C. P.L.C. L.L.C. L.L.P. L.P. P.C. P.A. N.A.
    J.S.C. Ph.D. M.D. J.D. B.A. M.A. B.Sc. M.Sc. D.Phil. M.B.A. M.P. Q.C. K.C. J.P. D.C. N.Y. L.A. A.Ş. T.C.
    K.K.T.C. A.E. A.G. Co. Ltd. Inc. No. Nos. Art. Arts. Vol. Ed. Eds. St. Nr. Tel. Op. Cit. Ibid. Id. Cf. Q.B.
    K.B. A.C. W.L.R. E.R. H.L. C.A. P.D. Ch. Fam. Ct. Crim. Civ. App. Supp.
""".split())
# Words before a capital letter with a full stop that make it a label, not an initial ("Annex B.", "Part C.").
_LETTER_LABELS = frozenset("""
    annex annexe appendix schedule part section article chapter exhibit table figure fig option grade class type
    group category point item note plan block box room flat cell wing building zone area phase stage level series
    list team unit form rule paragraph para clause title book volume vol division sub-section subsection count
    tab plot gate platform page row column model version track route tier sector district camp hall ward block
    letter photo photograph document doc tape cassette exhibit annex vitamin hepatitis protocol
""".split())
# Words before initials that name a person or a relative (apposition: "a witness, A.K."; or a plain modifier: "his
# brother A.K.", "officers A.K. and B.L."). Kinship words of the Oxford English Dictionary, the person words of the
# Court's judgments (witness, victim, co-accused, detainee) and of police and prison reports.
_PERSON_NOUNS = frozenset("""
    witness witnesses eyewitness eyewitnesses victim victims suspect suspects accused co-accused defendant
    co-defendant co-defendants detainee detainees prisoner prisoners inmate inmates cellmate cellmates convict
    informant informants complainant complainants claimant applicant applicants plaintiff petitioner deceased
    brother brothers sister sisters son sons daughter daughters father mother parent parents husband wife spouse
    widow widower partner fiancé fiancée fiance fiancee child children grandson granddaughter grandchild
    grandchildren grandfather grandmother grandparents uncle aunt nephew niece cousin cousins stepfather stepmother
    stepson stepdaughter stepbrother stepsister half-brother half-sister son-in-law daughter-in-law brother-in-law
    sister-in-law father-in-law mother-in-law relative relatives kinsman friend friends neighbour neighbours
    neighbor neighbors colleague colleagues co-worker co-workers acquaintance flatmate roommate lodger tenant
    landlord landlady employee employees worker workers guard guards warder warders officer officers policeman
    policemen policewoman gendarme gendarmes soldier soldiers serviceman servicemen investigator investigators
    prosecutor doctor doctors physician nurse midwife psychiatrist psychologist surgeon expert experts teacher
    pupil student students journalist journalists reporter editor lawyer advocate interpreter translator
    driver passenger passengers shopkeeper owner mayor headman villager villagers resident residents
    individual individuals person persons man men woman women boy boys girl girls minor minors baby girlfriend
    boyfriend lover companion mistress stepchild foster
""".split())
_PLURAL_NOUNS = frozenset("""
    witnesses eyewitnesses victims suspects co-defendants detainees prisoners inmates cellmates informants
    complainants applicants brothers sisters sons daughters parents children grandchildren grandparents cousins
    relatives friends neighbours neighbors colleagues co-workers employees workers guards warders officers
    policemen gendarmes soldiers servicemen investigators doctors experts students journalists passengers
    villagers residents individuals persons men women boys girls minors
""".split())
# Verbs of what a person says or does, after a name ("A.K. stated that ..."), from the reports of witness evidence
# in the Court's judgments.
_ACT_VERBS = frozenset("""
    stated states said says testified testifies told tells submitted submits alleged alleges claimed claims
    confirmed confirms denied denies explained explains added adds replied replies maintained maintains
    contended contends asserted asserts declared declares noted notes indicated indicates reported reports
    complained complains lodged lodges filed files appealed appeals applied applies asked asks requested requests
    refused refuses admitted admits agreed agrees identified identifies recognised recognized saw sees heard hears
    was were is are had has have did does died dies disappeared returned went came arrived left lived lives
    worked works signed signs wrote writes gave gives made makes received receives brought brings took takes
    attended attends visited visits met meets called calls informed informs answered answers acknowledged
    described describes recalled recalls insisted insists retracted withdrew withdraws stressed stresses
    telephoned phoned rang threatened attacked assaulted hit struck shot killed stabbed punched kicked pleaded
    confessed escaped fled refused remained stayed married divorced gave
""".split())
# Capital groups that are no initials in prose: common English and legal acronyms written without full stops.
_NOT_CAP_INITIALS = frozenset("""
    UK US USA EU UN TV OK ID IT PC DC QC KC MP JP AD BC CD DVD GP HM HMP HMRC NHS CPS DPP RAF GCHQ MOD
    BBC ITV RTE CEO CFO MD GM VAT PAYE ATM PIN SIM SMS DNA HIV AIDS IQ ECHR ECJ CJEU GC GDPR TFEU TEU OJ ECR EAT
    CPR PD FCO FBI CIA KGB FSB MVD OK OHCHR UNHCR ICRC NGO NGOs ICJ ICC USSR CIS NATO OSCE PACE CPT ECRI EEC EC
    EEA EFTA ECB EIB TV RSC RSI WLR AC QB KB EWCA EWHC UKHL UKSC CA HL CHR ICCPR UDHR UNCAT UNCRC CEDAW
    II III IV VI VII VIII IX XI XII XIII XIV XV XVI XVII XVIII XIX XX XXI LLC LLP PLC LTD INC SA AG AB NV BV
    AS OY GMBH SPA SRL SAS SARL OOO ZAO OAO PAO AO TOV TOO AD EAD EOOD OOD DOO DD KFT ZRT UAB SIA OU
    AN AS AT BE BY DO GO HE IF IN IS ME MY NO OF ON OR SO TO UP WE YES THE AND FOR NOT BUT ALL ANY ARE WAS HAS
    HIS HER ITS OUR WHO MRS MR MS DR ST NB PS VS PP ED EDS NR TEL FAX REF
    EUR USD GBP FRF DEM ITL ESP TRL TRY RUB SUR PLN PLZ UAH BGN BGL RON ROL HUF CZK SKK HRK CHF SEK NOK DKK ISK GRD
    PTE BEF NLG ATS FIM IEP LUF CYP MTL EEK LVL LTL SIT MKD ALL AMD AZN AZM GEL MDL RSD YUM BAM BYN BYR KZT JPY CNY
    INR AUD CAD NZD ZAR BRL MXN ARS ECU XEU
""".split())
_DETERMINERS = frozenset({"the", "a", "an"})


# ---------------------------------------------------------------------------
# 1 to 3. Initials
# ---------------------------------------------------------------------------

# One initial: a capital and at most two small letters ("A", "Kh", "Yu", "Dzh" are the first letters of
# transliterated names), then a full stop; a hyphen may join two initials ("J.-P.", "C-G.").
_INI = r"(?:[^\W\d_][" + _HYPHENS + r"])?[^\W\d_]{1,3}\."
_RANK_TITLES = (r"Officer|Constable|Sergeant|Inspector|Detective|Corporal|Private|Witness|Judge|Captain|Major|"
                 r"Lieutenant|Colonel|Commissioner|Superintendent|PC|DC|DS|DI|WPC|WDC")
# One scan for the titles; the three forms below are tried at the end of each title.
_TITLE_ANY_RE = re.compile(r"(?<![\w.])(?P<title>" + _COURTESY + r"|" + _RANK_TITLES + r")\.?(?![a-z0-9])")
_COURTESY_ONLY_RE = re.compile(_COURTESY)
# Initials only after a courtesy title: "Mr A.B.", "Mrs Kh.Yu.".
_TITLE_INI_RE = re.compile(
    _SP + r"{1,2}(?P<ini>" + _INI + r"(?:[" + _HYPHENS + r"]?" + _INI + r"|" + _SP + r"(?=[^\W\d_]{1,3}\.)" + _INI
    + r"){0,3})"
)
# A title before a capital without its full stop: "Mr J Grainger", "Miss M", "Officer M" (initials written without
# stops).
_TITLE_LETTER_RE = re.compile(
    _SP + r"{1,2}(?P<ini>[A-Z])(?![\w.'’])(?:" + _SP + r"(?P<sur>(?:Ma?c|O['’])?[A-Z][\w'’\-]+))?"
)
# Initials glued to the surname: "Mr M.Fischbach", "MrL.Wildhaber" (a text extracted from a PDF).
_GLUED_RE = re.compile(_SP + r"?(?P<name>(?:[A-Z]\.){1,3}(?:Ma?c|O['’])?[A-Z][a-z][\w'’\-]+)")
# A group of initials alone: two to four initials with no space ("A.K.", "Kh.A.", "J.-P."), or single capitals with
# one space between them ("L. R.", "K. K."), a possessive "'s" allowed after it.
_GROUP_RE = re.compile(
    r"(?<![\w.\-'’‐‑])(?P<g>" + _INI + r"(?:[" + _HYPHENS + r"]?" + _INI + r"){1,3}|[A-Z]\.(?:" + _SP + r"[A-Z]\.){1,2})"
    r"(?![\w])(?!['’](?!s(?![\w])))"
)
_SINGLE_RE = re.compile(r"(?<![\w.\-'’‐‑])(?P<g>[^\W\d_]\.)(?![\w])(?!['’](?!s(?![\w])))")
_CAPS_RE = re.compile(r"(?<![\w.\-/&'’‐‑])(?P<g>[A-Z]{2,3})(?![\w\-/&])(?!['’](?!s(?![\w])))")
_ROMAN_RE = re.compile(r"[IVX]+|X?L|XL?X*|C|CC")  # the numbers of parts, chapters and sections ("Part II")
_VERB_AFTER_RE = re.compile(r"\.?" + _SP + r"{1,2}(?:also" + _SP + r"|then" + _SP + r"|later" + _SP
                            + r"|subsequently" + _SP + r"|allegedly" + _SP + r")?([a-z]+)")
_POSS_AFTER_RE = re.compile(r"\.?['’]s(?![\w])")
_LIST_GAP_RE = re.compile(r",?" + _SP + r"{0,2}(?:(?:and|or|&)" + _SP + r"{1,2})?")
_CASE_V_AFTER_RE = re.compile(_SP + r"{1,2}v\.?" + _SP)
_DECLARED_RE = re.compile(r"[(“\"‘']" + _SP + r"?(?:the" + _SP + r")?$")


def _initials_ok(group: str, alone: bool = True) -> bool:
    """``group`` ("A.K.", "Kh.Yu.", "F.Ö.") is a set of initials: each part a capital and small letters, at most
    three letters. ``alone`` (no courtesy title before it): not a dotted abbreviation of English prose either."""
    parts = [p for p in re.split(r"[.\-‐‑ \u00a0]", group) if p]
    if not parts:
        return False
    for p in parts:
        if not p[0].isupper() or len(p) > 3 or (len(p) > 1 and not p[1:].islower()):
            return False
    return not alone or re.sub(r"[ \u00a0]", "", group) not in _NOT_INITIALS


def _compact(group: str) -> str:
    return re.sub(r"[ \u00a0]", "", group).rstrip(".")


def _title_initials(text: str, out: list, known: set) -> None:
    b = _bundle()
    for t in _TITLE_ANY_RE.finditer(text):
        title = t.group("title")
        courtesy = _COURTESY_ONLY_RE.fullmatch(title) is not None
        m = _TITLE_INI_RE.match(text, t.end()) if courtesy else None
        if m is not None:
            ini = m.group("ini")
            s, e = m.start("ini"), m.end("ini")
            if _initials_ok(ini, alone=False) and not text[e:e + 1].isalpha() \
                    and not _name_like_next(_word_after(text, e)):
                # "Mr A. Smith": initials and a surname, the title rule takes the whole name
                out.append((s, e - 1, "PERSON", "title_initials"))  # the last full stop stays in the text
                known.add(_compact(ini))
                continue
        m = _TITLE_LETTER_RE.match(text, t.end())
        if m is not None:
            sur = m.group("sur")
            if sur:
                low = _low(sur)
                if not (sur.isupper() or low in b.stopwords or low in b.months_days or lc.legal_form(sur, b)):
                    out.append((m.start("ini"), m.end("sur"), "PERSON", "title_initials"))
            else:
                out.append((m.start("ini"), m.end("ini"), "PERSON", "title_initials"))
                known.add(m.group("ini"))
            continue
        if title in ("Mr", "Mrs", "Ms", "Dr"):
            m = _GLUED_RE.match(text, t.end())
            if m is not None:
                out.append((m.start("name"), m.end("name"), "PERSON", "title_initials"))


# The initial of a surname after a name: a space, a capital and at most two small letters, a full stop.
_TRAIL_INI_RE = re.compile(_SP + r"(?P<ini>[^\W\d_]{1,3})\.(?![\w'’])")
_WORD_BACK_RE = re.compile(r"(" + _WORD + r")\.?" + _SP + r"{1,2}$")


def _trailing_initial(text: str, out: list) -> None:
    b = _bundle()
    for m in _TRAIL_INI_RE.finditer(text):
        ini = m.group("ini")
        if not ini[:1].isupper() or (len(ini) > 1 and not ini[1:].islower()) or ini + "." in _NOT_INITIALS:
            continue  # "Commission No.": an abbreviation, not the initial of a surname
        if _name_like_next(_word_after(text, m.end())):
            continue  # "Zalina B. Kaya": a middle initial, the name rules take the whole name
        if _CASE_V_AFTER_RE.match(text, m.end()):
            continue  # "Smith R. v. Jones": a citation
        # the name words before the initial (at most three), back to a courtesy title or to the line start
        pos = m.start() + 1
        words: list[tuple[int, str]] = []
        titled = False
        while len(words) < 3:
            w = _WORD_BACK_RE.search(text, max(0, pos - 40), pos)
            if w is None:
                break
            word = w.group(1)
            low = _low(word)
            if low in _COURTESY_LOW and word[:1].isupper():
                titled = True
                break
            if words and w.group(0).rstrip(" \u00a0\uf020").endswith("."):
                break  # "residing at Everett. Commission No.": a full stop ends the sentence before the name
            if not word[:1].isupper() or word.isupper() or low in b.titles or low in b.months_days \
                    or low in b.stopwords or lc.legal_form(word, b) or low in _LETTER_LABELS:
                break
            words.append((w.start(1), word))
            pos = w.start(1)
        if not words:
            continue
        first_start, first = words[-1]
        if not titled:
            if _low(first) not in b.all_first_names or _english_word(first):
                continue  # "Annex B.", "Grade A.": a label and a letter
        out.append((first_start, m.end("ini"), "PERSON", "trailing_initial"))


_RELATION_AFTER_RE = re.compile(
    r"\.?," + _SP + r"{1,2}(?:(?:the|his|her|their|its|a|an)" + _SP + r"+)?(?:(?:applicant|applicants|first" + _SP
    + r"+applicant|second" + _SP + r"+applicant|victim|deceased)['’]s?" + _SP + r"+)?(?P<n>[a-z][a-z\-]+)")
_CERTAIN_BEFORE_RE = re.compile(r"(?i:\ba" + _SP + r"+certain)" + _SP + r"+$")


# Verbs that an acronym takes as often as a person ("KYC is", "VAT was", "the DLP had"): no person evidence for a
# group of capitals without full stops.
_COPULAS = frozenset({"was", "were", "is", "are", "had", "has", "have", "did", "does", "made", "makes", "gave",
                      "gives", "took", "takes", "came", "went", "left", "remained", "stayed", "received", "receives"})


def _person_place(text: str, s: int, e: int, dotted: bool) -> bool:
    """The initials at ``text[s:e]`` stand where a person stands: after a person word or "a certain", before a
    verb of a person, with a possessive, or before an apposition that names a relative or a role ("P.M., the
    applicant's mother"). For capitals without full stops ("DM") a copula or an auxiliary is no evidence."""
    w, _k = _word_before(text, s)
    if (w in _PERSON_NOUNS and not _possessive_before(text, s)) or _CERTAIN_BEFORE_RE.search(text, max(0, s - 14), s):
        return True
    v = _VERB_AFTER_RE.match(text, e)
    if v is not None and v.group(1) in _ACT_VERBS and (dotted or v.group(1) not in _COPULAS):
        return True
    r = _RELATION_AFTER_RE.match(text, e - 1 if dotted and text[e - 1:e] == "." else e)
    if r is not None and r.group("n") in _PERSON_NOUNS:
        return True
    return _POSS_AFTER_RE.match(text, e - 1 if dotted and text[e - 1:e] == "." else e) is not None


def _strong_person_place(text: str, s: int, e: int) -> bool:
    """A person word or "a certain" right before, or a relative or a role in apposition right after."""
    w, _k = _word_before(text, s)
    if (w in _PERSON_NOUNS and not _possessive_before(text, s)) or _CERTAIN_BEFORE_RE.search(text, max(0, s - 14), s):
        return True
    r = _RELATION_AFTER_RE.match(text, e - 1 if text[e - 1:e] == "." else e)
    return r is not None and r.group("n") in _PERSON_NOUNS


_MID_BEFORE_RE = re.compile(r"(?<![\w'’\-])[a-z][a-z'’\-]*" + _SP + r"{1,2}$")
_MID_AFTER_RE = re.compile(_SP + r"{1,2}(?!v\.?" + _SP + r")(?:[a-z]|\d)")


def _mid_sentence_letter(text: str, s: int, e: int) -> bool:
    """A capital with its full stop inside a sentence: a lower-case word before it and a lower-case word or a number
    after it ("met with M. on 2 July", "the children P. and J. be taken"): an initial, not a sentence end."""
    return _MID_BEFORE_RE.search(text, max(0, s - 30), s) is not None and _MID_AFTER_RE.match(text, e) is not None


_SHORT_NUMBER_BEFORE_RE = re.compile(r"(?<![\d.,/])\d{1,3}[ \u00a0]*$")


def _excluded_letter(text: str, s: int, e: int, caps: bool = False) -> bool:
    """A capital letter or a group that is a label, a party of a cited case or the letter of a numbered thing
    ("Annex B.", "room 12 B.", "R. v. Smith")."""
    w, _k = _word_before(text, s)
    if w in _LETTER_LABELS or w in ("no", "nos", "number", "page", "pp", "p"):
        return True
    if not caps and _SHORT_NUMBER_BEFORE_RE.search(text, max(0, s - 6), s):
        return True
    if _CASE_V_AFTER_RE.match(text, e):
        return True  # "R. v. Smith", "I. v. Ruritania": a party of a cited case
    return False


def _context_initials(text: str, out: list, known: set) -> None:
    """Rule 3: dotted groups ("A.K."), single dotted capitals ("B.") and capital groups ("DM")."""
    found: list[list] = []  # [start, end, group, kind, in a person place]
    if "." in text:
        for m in _GROUP_RE.finditer(text):
            g = m.group("g")
            if not _initials_ok(g, alone=False):
                continue
            s, e = m.start("g"), m.end("g")
            if _excluded_letter(text, s, e):
                continue
            if not _initials_ok(g) and not _strong_person_place(text, s, e):
                continue  # "U.S.", "P.M.": an abbreviation, unless a person word stands with it
            found.append([s, e, _compact(g), "dotted", _compact(g) in known or _person_place(text, s, e, True)])
        for m in _SINGLE_RE.finditer(text):
            g = m.group("g")
            s, e = m.start("g"), m.end("g")
            if not g[0].isupper() or _excluded_letter(text, s, e) or _line_start(text, s):
                continue
            nxt = _word_after(text, e)
            if nxt and nxt[:1].isupper() and not _english_word(nxt):
                continue  # "B. Kaya": an initial before a surname, the name rules read it
            ok = _person_place(text, s, e, True) or _mid_sentence_letter(text, s, e)
            found.append([s, e, g[0], "single", ok])
    b = _bundle()
    caps_seen: dict[str, list] = {}
    for m in _CAPS_RE.finditer(text):
        g = m.group("g")
        if g in _NOT_CAP_INITIALS or _ROMAN_RE.fullmatch(g):
            continue
        s, e = m.start("g"), m.end("g")
        caps_seen.setdefault(g, []).append((s, e))
    for g, places in caps_seen.items():
        # a group the text writes after a determiner or declares in brackets is an acronym of a body ("the DLP",
        # "(the “NBI”)"); a group inside a line of capitals is a heading
        org_like = False
        for s, e in places:
            w, _k = _word_before(text, s)
            if w in _DETERMINERS or _DECLARED_RE.search(text, max(0, s - 8), s):
                org_like = True
                break
        if org_like:
            continue
        if g.lower() in b.acronyms and not any(_word_before(text, s)[0] in _PERSON_NOUNS
                                               and not _possessive_before(text, s) for s, e in places):
            continue  # a known acronym is a person only when a person word stands right before it once ("his
            # brother, AM,"); then its other uses are that person too
        for s, e in places:
            before = text[max(0, s - 30):s]
            after = text[e:e + 30]
            if re.search(r"[A-Z]{2,}[ \u00a0]*$", before) or re.match(r"[ \u00a0]*[A-Z]{2,}", after):
                continue  # inside a run of capitals
            if _excluded_letter(text, s, e, caps=True) or g in ("AM", "PM") and re.search(r"\d[ \u00a0]?$", text[max(0, s - 3):s]):
                continue
            if re.match(r"[ \u00a0]?\d", text[e:e + 2]):
                continue  # "FRF 10,000", "TRL 5,000": an amount
            found.append([s, e, g, "caps", g in known or _person_place(text, s, e, False)])
    # a group of capitals with only verb evidence ("ZW explained the order") is a person when the text gives it
    # that place twice or more, or a stronger place once (a person word before it, a possessive, an apposition)
    caps_votes: dict[str, list[bool]] = {}
    for item in found:
        if item[3] == "caps" and item[4]:
            caps_votes.setdefault(item[2], []).append(_strong_person_place(text, item[0], item[1])
                                                      or _POSS_AFTER_RE.match(text, item[1]) is not None)
    for item in found:
        if item[3] == "caps" and item[4] and item[2] not in known:
            votes = caps_votes.get(item[2], [])
            if len(votes) < 2 and not any(votes):
                item[4] = False
    found.sort()
    # a list of initials with one person place: "officers A.K., B.L. and C.M. stated"
    for _round in range(2):
        for i in range(len(found)):
            if found[i][4] or found[i][3] == "single":
                continue
            for j in (i - 1, i + 1):
                if not 0 <= j < len(found) or not found[j][4]:
                    continue
                a, z = (found[j], found[i]) if j < i else (found[i], found[j])
                gap = text[a[1]:z[0]]
                if _LIST_GAP_RE.fullmatch(gap) is not None and gap.strip(" \u00a0"):
                    found[i][4] = True
                    break
    for s, e, g, kind, ok in found:
        if ok:
            known.add(g)
    for s, e, g, kind, ok in found:
        if not (ok or g in known):
            continue
        if kind == "single" and not ok and _word_before(text, s)[0] in _DETERMINERS:
            continue  # "the B.": no person
        end = e - 1 if text[e - 1] == "." else e
        out.append((s, end, "PERSON", "context_initials"))


# ---------------------------------------------------------------------------
# 4. Names in apposition
# ---------------------------------------------------------------------------

_PARTICLES = frozenset({"de", "da", "di", "del", "della", "der", "den", "van", "von", "du", "le", "la", "bin",
                        "ibn", "al", "el", "ben", "ter", "ten", "y", "zu", "ap", "ab", "dos", "das"})
_APPOS_GAP_RE = re.compile(r"(?:," + _SP + r"{1,2}|" + _SP + r"{1,2}(?:(?:called|named)" + _SP + r"{1,2})?)(?=[^\W\d_])")
_LOWER_WORD_RE = re.compile(r"(?<![\w\-'’])[a-z][a-z\-]*(?![\w'’])")


def _lower_words(text: str) -> list[tuple[int, int, str]]:
    """Every word written in small letters, with its place: one scan of the text that several rules share (a set
    lookup per word is faster than a long alternation of literal words)."""
    return [(m.start(), m.end(), m.group()) for m in _LOWER_WORD_RE.finditer(text)]


_NAME_TOK_RE = re.compile(r"(" + _WORD + r")")
_NAME_GAP_RE = re.compile(_SP + r"(?=[^\W\d_])")


def _name_at(text: str, pos: int, max_words: int = 4) -> Optional[tuple[int, list[str]]]:
    """The end of a name that starts at ``pos`` and its words: capitalised words, particles between them, on one
    line, at most ``max_words`` capitalised words."""
    words: list[str] = []
    k = pos
    end = None
    caps = 0
    while caps < max_words:
        m = _NAME_TOK_RE.match(text, k)
        if m is None:
            break
        w = m.group(1)
        if w[:1].isupper():
            if w.isupper() and len(w) > 1 and not caps:
                return None  # a word in capitals is a heading or an acronym
            words.append(w)
            caps += 1
            end = m.end()
        elif w.lower() in _PARTICLES and caps:
            words.append(w)
        else:
            break
        g = _NAME_GAP_RE.match(text, m.end())
        if g is None:
            break
        k = g.end()
    if end is None:
        return None
    while words and not words[-1][:1].isupper():
        words.pop()
    return end, words


def _person_name_ok(words: list[str], strict_first: bool = True) -> bool:
    """The capitalised words are a person's name: no title, role, month, legal form or company word; the first
    word a given name of the lexicon or no English word (``strict_first``); not only places."""
    b = _bundle()
    caps = [re.sub(r"['’]s$", "", w) for w in words if w[:1].isupper()]
    if not caps:
        return False
    for core in caps:
        low = _low(core)
        if low in b.titles or low in b.months_days or low in b.stopwords or low in b.roles \
                or low in b.legal_terms or low in b.org_suffixes or low in b.org_generic or lc.legal_form(core, b):
            return False
        if low in _PERSON_NOUNS:
            return False
    flow = _low(caps[0])
    if strict_first and flow not in b.all_first_names and _english_word(caps[0]):
        return False
    if all(_low(w) in b.places for w in caps):
        return False
    if len(caps) == 1 and flow not in b.all_first_names and (flow in b.places or _english_word(caps[0])):
        return False
    return True


_LIST_NEXT_RE = re.compile(r"(?:," + _SP + r"{1,2}(?:and" + _SP + r"{1,2})?|" + _SP + r"{1,2}and" + _SP
                           + r"{1,2})(?=[^\W\d_])")


def _appositions(text: str, out: list, words: list) -> None:
    for ws, we, noun in words:
        if noun not in _PERSON_NOUNS:
            continue
        g = _APPOS_GAP_RE.match(text, we)
        if g is None:
            continue
        pos = g.end()
        items = 0
        plural = noun in _PLURAL_NOUNS
        while items < (6 if plural else 1):
            got = _name_at(text, pos)
            if got is None:
                break
            end, words = got
            if not _person_name_ok(words):
                break
            if text[end:end + 1] == "." and end - pos <= 3:
                break  # an initial: the initials rule reads it
            out.append((pos, end, "PERSON", "apposition"))
            items += 1
            if not plural:
                break
            gap = _LIST_NEXT_RE.match(text, end)
            if gap is None:
                break
            pos = gap.end()


# ---------------------------------------------------------------------------
# 5 and 7. Parties defined in brackets in the opening paragraph
# ---------------------------------------------------------------------------

_QUOTE_OPEN = "“\"‘'«"
_QUOTE_CLOSE = "”\"’'»"
_ORDINALS = r"(?:first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|\d{1,2}(?:st|nd|rd|th))"
_ORG_PARTY_WORDS = (r"compan(?:y|ies)|association|associations|party|parties|union|unions|organisation|"
                    r"organization|newspaper|foundation|society|bank|church|congregation|federation|trust|firm|"
                    r"cooperative|co-operative|community|monastery|parish|club|corporation|institution|NGO|"
                    r"non-governmental[ \u00a0]+organisation")
_DEFINED_RE = re.compile(
    r"[ \u00a0]*\([ \u00a0]*[" + _QUOTE_OPEN + r"][ \u00a0]*the[ \u00a0]+(?:" + _ORDINALS + r"[ \u00a0]+)?"
    r"applicants?(?P<org>[ \u00a0]+(?:" + _ORG_PARTY_WORDS + r"))?[ \u00a0]*[" + _QUOTE_CLOSE + r"]"
)
_BACK_TOKEN_RE = re.compile(r"(" + _WORD + r"\.?|&|\d+)[ \u00a0]*$")


def _name_back(text: str, end: int, org: bool, max_words: int = 7) -> Optional[int]:
    """The start of the name that ends at ``end``: capitalised words, particles, initials (and, for a body,
    "&", "of", "and", digits and legal forms between them), back to a courtesy title, a comma or a lower-case word."""
    b = _bundle()
    pos = end
    start = None
    n = 0
    while n < max_words:
        m = _BACK_TOKEN_RE.search(text, max(0, pos - 60), pos)
        if m is None:
            break
        tok = m.group(1)
        core = tok.rstrip(".")
        low = _low(core) if core else ""
        if tok.endswith(".") and len(core) > 3 and not (org and lc.legal_form(tok, b)) and pos != end:
            break  # "the newspaper Gazeta Pollna. Libertine, a ...": a full stop ends the sentence before the name
        if tok[:1].isupper():
            if not org and (low in _COURTESY_LOW or low in b.titles):
                break  # the title stays readable
            if low in _NATIONALITY_STOP or (low in b.stopwords and low not in ("the", "of", "and", "for")) \
                    or low in b.months_days:
                break
            start = m.start(1)
        elif org and (tok in ("&",) or low in ("of", "and", "for", "the", "de", "du", "des", "der", "di", "y")):
            pass  # a connector inside a body name: kept only when a capitalised word comes before it
        elif not org and low in _PARTICLES:
            pass
        else:
            break
        pos = m.start(1)
        n += 1
        if pos > 0 and text[pos - 1] in ",;:(\n\r":
            break
    if start is None:
        return None
    # a connector at the start is no part of the name
    while True:
        m = re.match(r"(?i:of|and|for|the|de|du|des|der|di|y|&)[ \u00a0]+", text[start:end])
        if not m:
            break
        start += m.end()
    return start


_NATIONALITY_STOP = frozenset({"national", "nationals", "citizen", "citizens", "by", "and"})


def _defined_name_ok(words: list[str]) -> bool:
    """The words right before ("the applicant") are a name: the bracket names a person, so ordinary words are
    accepted ("Grattan Bond"); no title, role, month, legal form, nationality or place alone."""
    b = _bundle()
    caps = [re.sub(r"['’]s$", "", w) for w in words if w[:1].isupper()]
    if not caps:
        return False
    for core in caps:
        low = _low(core)
        if low in b.titles or low in b.months_days or low in b.stopwords or low in b.roles or lc.legal_form(core, b) \
                or low in _PERSON_NOUNS or _TREATY_ADJ_LIKE.fullmatch(core) and len(caps) == 1:
            return False
    return not all(_low(w) in b.places for w in caps)


# Adjectives of nationality and of place (the member States of the Council of Europe and of the EU, their
# neighbours and the states of origin that the Court's judgments name most): never a name alone.
_NATIONALITIES = frozenset("""
    albanian andorran armenian austrian azerbaijani belgian bosnian british bulgarian croatian cypriot czech danish
    dutch english estonian finnish french georgian german greek hungarian icelandic irish italian latvian
    liechtenstein lithuanian luxembourgish luxembourg maltese moldovan monegasque montenegrin macedonian norwegian
    polish portuguese romanian russian sammarinese san serbian slovak slovakian slovenian spanish swedish swiss
    turkish ukrainian scottish welsh european american canadian mexican brazilian argentinian chilean colombian
    peruvian venezuelan cuban chinese japanese korean indian pakistani afghan afghani bangladeshi iranian iraqi syrian
    lebanese israeli palestinian jordanian egyptian libyan tunisian algerian moroccan nigerian ghanaian kenyan
    somali sudanese ethiopian eritrean congolese cameroonian senegalese ivorian guinean malian angolan south
    african australian vietnamese thai filipino indonesian malaysian kazakh kazakhstani uzbek uzbekistani kyrgyz
    tajik turkmen belarusian chechen ingush dagestani kurdish arab arabic jewish muslim christian catholic orthodox
    roma romani sinti gypsy soviet yugoslav ottoman cypriote northern southern eastern western
""".split())


class _NationalityMatcher:
    """``fullmatch(word)``: a capitalised adjective of nationality or of place (the list above)."""

    @staticmethod
    def fullmatch(word: str) -> bool:
        return bool(word) and word[:1].isupper() and word.lower() in _NATIONALITIES


_TREATY_ADJ_LIKE = _NationalityMatcher()
_LIST_BEFORE_RE = re.compile(r"(?:," + _SP + r"{1,2}(?:and" + _SP + r"{1,2})?|" + _SP + r"{1,2}and" + _SP + r"{1,2})$")
_TITLE_BEFORE_RE = re.compile(_COURTESY + r"\.?" + _SP + r"{1,2}$")


def _defined_parties(text: str, out: list) -> None:
    if "pplicant" not in text:
        return
    b = _bundle()
    for m in _DEFINED_RE.finditer(text):
        org = m.group("org") is not None
        plural = "applicants" in m.group(0)
        end = m.start()
        while end > 0 and text[end - 1] in " \u00a0":
            end -= 1
        for _item in range(10):
            if end <= 0 or not (text[end - 1].isalnum() or text[end - 1] in ".’'"):
                break
            start = _name_back(text, end, org)
            if start is None or start >= end:
                break
            words = re.findall(_WORD, text[start:end])
            if org:
                if not words or (all(_english_word(w) for w in words if w[:1].isupper())
                                 and not any(lc.legal_form(w, b) for w in words)):
                    break
                out.append((start, end, "ORG", "applicant_body"))
            else:
                if not words or not _defined_name_ok(words):
                    break
                out.append((start, end, "PERSON", "applicant_name"))
            if not plural:
                break
            # the list before: "<name>, <name> and <name> ("the applicants")", a title before each name
            p = start
            t = _TITLE_BEFORE_RE.search(text, max(0, p - 8), p)
            if t is not None:
                p = t.start()
            g = _LIST_BEFORE_RE.search(text, max(0, p - 8), p)
            if g is None:
                break
            end = g.start()


# ---------------------------------------------------------------------------
# 6. The composition of the Court
# ---------------------------------------------------------------------------

# The cue of the composition paragraph: "composed of:" with a colon or a line break after it, or "composed of the
# following judges" (a court martial "composed of Squadron Leader X" in the facts is prose, not this paragraph).
_COMPOSED_RE = re.compile(r"(?i)composed[ \u00a0]+of(?:[ \u00a0]+the[ \u00a0]+following[ \u00a0]+(?:judges|members)[ \u00a0]*:?"
                          r"|[ \u00a0]*:|[ \u00a0]*\n)")
# Role words of the composition paragraph (Rules 1, 8 and 18 of the Rules of Court): never part of a name.
_ROLE_ITEMS = frozenset("""
    president vice-president judges judge registrar deputy section ad hoc substitute presiding acting jurisconsult
    members member chamber committee grand court commission rapporteur advocate general
""".split())
_COMPOSITION_END_RE = re.compile(r"\.[ \u00a0]*(?:\n|$)|\.[ \u00a0]+(?=[A-Z][a-z]+[ \u00a0]+[a-z])|\n[ \u00a0]*\n|"
                                 r"(?:^|\n)[ \u00a0]*(?:Having|Delivers|After|PROCEDURE|THE[ \u00a0])", re.M)
_COMP_TOKEN_RE = re.compile(r"[^\W\d_]{1,3}\.(?=[ \u00a0]?[^\W\d_])|" + _WORD + r"|[,;:\n]")


def _composition(text: str, out: list) -> None:
    """Rule 6: the names of the composition paragraph, split at commas, line breaks and "and"; role words and
    titles stay readable."""
    if "omposed" not in text:
        return
    b = _bundle()
    for m in _COMPOSED_RE.finditer(text):
        stop = _COMPOSITION_END_RE.search(text, m.end(), m.end() + 2500)
        seg_end = stop.start() if stop else min(len(text), m.end() + 2500)
        run: list[tuple[int, int, str]] = []

        def flush() -> None:
            words = [w for w in run]
            while words and (_low(words[0][2].rstrip(".")) in _COURTESY_LOW or _low(words[0][2].rstrip(".")) in b.titles
                             or _low(words[0][2]) in ("sir", "judge", "lord", "lady", "dame")):
                words.pop(0)
            if not words or any(_low(w[2].rstrip(".")) in _ROLE_ITEMS for w in words):
                return
            caps = [w[2] for w in words if not w[2].endswith(".")]
            if not caps or any(_low(w) in b.months_days for w in caps):
                return
            if all(_english_word(w) and _low(w) not in b.all_first_names for w in caps):
                return
            s0, e0 = words[0][0], words[-1][1]
            if text[e0 - 1:e0] == ".":
                e0 -= 1
            out.append((s0, e0, "PERSON", "composition"))

        for t in _COMP_TOKEN_RE.finditer(text, m.end(), seg_end):
            w = t.group(0)
            if w in ",;:\n" or w == "and" or not (w[:1].isupper() or (run and _low(w) in _PARTICLES)):
                if run:
                    flush()
                    run = []
                continue
            run.append((t.start(), t.end(), w))
        if run:
            flush()


# ---------------------------------------------------------------------------
# 6b. Judges named by a post-nominal, a judicial role after a name, a family named by its surname
# ---------------------------------------------------------------------------

# The judges of the senior courts of England and Wales, Ireland and the Commonwealth written with their judicial
# post-nominal ("Auld LJ", "Hardiman J", "Linden JA", "Lord Woolf MR"; Practice Direction on the citation of judges):
# the surname is a person, the post-nominal stays readable.
_POSTNOMINAL_RE = re.compile(
    r"(?<![\w\-'’])(?P<sur>(?:Ma?c|O['’])?[A-Z][a-zà-ÿ'’]+(?:-[A-Z][a-zà-ÿ'’]+)?)" + _SP
    + r"(?P<post>LJJ|LJ|JJA|JA|JJ|CJ|MR|VC|J)(?![\w])(?=[ \u00a0]*(?:,|;|\)|\.|and\b|said|held|stated|noted|"
    r"observed|considered|refused|granted|dismissed|allowed|in\b|at\b|with\b|giving|delivering|agreed|added|"
    r"concluded|found|ruled|accepted|rejected|[a-z]+ed\b|$))"
)
# A name, then its role in the Court or in the case ("<name>, first substitute judge", "<name>, ad hoc judge",
# "<name>, Section Registrar"; Rules 29 and 18 of the Rules of Court).
_ROLE_AFTER_RE = re.compile(
    r"," + _SP + r"{1,2}(?:the" + _SP + r"+)?(?:(?:first|second|third)" + _SP + r"+)?(?:substitute" + _SP + r"+judge|"
    r"ad" + _SP + r"+hoc" + _SP + r"+judge|judge" + _SP + r"+ad" + _SP + r"+hoc|(?:Deputy" + _SP + r"+)?(?:Section" + _SP
    + r"+)?Registrar|Jurisconsult|President" + _SP + r"+of" + _SP + r"+the" + _SP + r"+(?:Court|Chamber|Section)|"
    r"Vice-President" + _SP + r"+of" + _SP + r"+the" + _SP + r"+(?:Court|Section))(?![\w])"
)
# "the <Surname> family", "the <Surname> brothers": the surname of a family.
_FAMILY_WORDS = frozenset({"family", "families", "brothers", "sisters", "household", "clan"})
_FAMILY_BEFORE_RE = re.compile(
    r"(?<![\w])(?i:the)" + _SP + r"+(?P<sur>(?:Ma?c|O['’])?[A-Z][\w'’\-]+)" + _SP + r"+$"
)


def _judges_roles_families(text: str, out: list, words: list) -> None:
    b = _bundle()
    if re.search(r"[a-z][ \u00a0](?:LJJ|LJ|JA|JJ|CJ|MR|VC|J)\b", text):
        for m in _POSTNOMINAL_RE.finditer(text):
            sur = m.group("sur")
            low = _low(sur)
            w, _k = _word_before(text, m.start("sur"))
            if low in b.stopwords or low in b.months_days or low in _LETTER_LABELS or w in _LETTER_LABELS \
                    or low in b.places and m.group("post") == "J":
                continue  # "Schedule J", "Part J", "London J": a label or a place, not a judge
            if m.group("post") in ("J", "MR", "VC") and (_english_word(sur) and low not in b.common_words
                                                         and low not in b.all_first_names):
                continue  # "Paragraph J", "Section MR": an ordinary word before the letters
            out.append((m.start("sur"), m.end("sur"), "PERSON", "judge_postnominal"))
    if "udge" in text or "egistrar" in text or "resident" in text or "urisconsult" in text:
        for m in _ROLE_AFTER_RE.finditer(text):
            e = m.start()
            start = _name_back(text, e, False, max_words=5)
            if start is None or start >= e:
                continue
            nw = re.findall(_WORD, text[start:e])
            if nw and _defined_name_ok(nw) and len([x for x in nw if x[:1].isupper()]) >= 2:
                out.append((start, e, "PERSON", "role_after"))
    for ws, we, w in words:
        if w not in _FAMILY_WORDS:
            continue
        m = _FAMILY_BEFORE_RE.search(text, max(0, ws - 50), ws)
        if m is not None:
            sur = m.group("sur")
            low = _low(sur)
            if low in b.stopwords or low in b.places or _english_word(sur) and low not in b.common_words \
                    or _TREATY_ADJ_LIKE.fullmatch(sur):
                continue  # "the royal family", "the Turkish family"
            out.append((m.start("sur"), m.end("sur"), "PERSON", "family_name"))


# ---------------------------------------------------------------------------
# 8. Firms of solicitors
# ---------------------------------------------------------------------------

_FIRM = (r"(?P<firm>(?:Ma?c|O['’])?[A-Z][\w'’\-]*(?:(?:," + _SP + r"{1,2}|" + _SP + r"{1,2}(?:and|&)" + _SP + r"{1,2}|"
         + _SP + r"{1,2})(?:Ma?c|O['’])?[A-Z][\w'’\-]*){0,5})")
_FIRM_RE = re.compile(
    r"(?:(?P<by>represented" + _SP + r"+by|instructed" + _SP + r"+by|acting" + _SP + r"+through)|(?P<of>(?<![\w])of))"
    + _SP + r"{1,2}" + _FIRM + _SP + r"*," + _SP + r"*(?:a" + _SP + r"+(?:firm|partnership)" + _SP + r"+of" + _SP + r"+)?"
    r"(?P<kind>solicitors|lawyers|attorneys|advocates|legal" + _SP + r"+advisers|a" + _SP
    + r"+(?:solicitor|lawyer|legal" + _SP + r"+adviser|barrister|trainee" + _SP + r"+solicitor)"
    r"(?=" + _SP + r"+(?:practising|practicing|in|at|with|from)\b))"
)
_FIRM_KIND_WORDS = frozenset({"solicitors", "lawyers", "attorneys", "advocates", "advisers", "solicitor", "lawyer",
                              "adviser", "barrister"})


def _firms(text: str, out: list, words: list) -> None:
    b = _bundle()
    seen: set[int] = set()
    for ws, we, w in words:
        if w not in _FIRM_KIND_WORDS:
            continue
        # the cue and the firm name stand at most 160 characters before the kind word
        a = max(0, ws - 160)
        m = None
        for c in _FIRM_RE.finditer(text, a, min(len(text), we + 40)):
            if c.start("kind") <= ws < c.end("kind"):
                m = c
                break
        if m is None or m.start() in seen:
            continue
        seen.add(m.start())
        firm = m.group("firm")
        fw = re.findall(_WORD, firm)
        low0 = _low(fw[0]) if fw else ""
        if not fw or low0 in _COURTESY_LOW or low0 in b.titles:
            continue  # "represented by Mr X, a lawyer": a person
        if m.group("by") and not m.group("kind").endswith("s"):
            continue  # "represented by Ayla Kaya, a lawyer practising in ...": a person
        if all(_english_word(x) or _low(x) in b.places for x in fw):
            continue
        out.append((m.start("firm"), m.end("firm"), "ORG", "law_firm"))


# ---------------------------------------------------------------------------
# 9. Private organisations named after their kind
# ---------------------------------------------------------------------------

# A name of a body: an acronym ("PKK", "TKP/ML-TIKKO", "Dev-Yol"), or capitalised words with "of", "and", "for",
# "the" between them.
_BODY_NAME = (r"(?P<name>(?:[A-Z][\w'’\-/]*|[A-Z]{2,}[\w\-/]*)(?:" + _SP + r"(?:(?:of|and|for|the|de|du|des|i|og|y)"
              + _SP + r")?[A-Z0-9][\w'’\-/]*){0,6})")
# Kinds of private bodies (illegal organisations of the Court's judgments, parties, unions, associations,
# companies and the press).
# The kind noun (found first, in the word index), then an article within three words before it, then the name.
_ORG_ARTICLE_BEFORE_RE = re.compile(r"(?i:(?<![\w\-])(?:an?|the))(?:" + _SP + r"+(?:[a-z][a-z\-]*|[A-Z][a-z]+"
                                    r"(?:ian|ish|ese|ic)|human" + _SP + r"+rights)){0,3}" + _SP + r"+$")
_ORG_NAME_AFTER_RE = re.compile(
    _SP + r"*,?" + _SP + r"+(?:(?:called|named|known" + _SP + r"+as|namely|i\.e\.,?)" + _SP + r"+)?(?:the" + _SP
    + r"+)?(?P<q>[“\"‘'])?" + _BODY_NAME
)
# Capitalised words after a kind noun that are a role or a common noun of the text, never the name of the body
# ("the company Director", "the party Secretary").
_ORG_NOT_NAMES = frozenset({"director", "directors", "secretary", "manager", "chairman", "chairperson", "president",
                            "board", "member", "members", "owner", "owners", "management", "headquarters", "office",
                            "ltd", "limited", "inc", "plc", "registrar", "treasurer", "leader", "leaders",
                            "spokesman", "spokesperson", "official", "officials", "lawyer", "lawyers"})
_ORG_AFTER_RE = re.compile(
    r"," + _SP + r"*(?i:an?" + _SP + r"+(?P<mods>(?:[\w\-]+" + _SP + r"+){0,3})"
    r"(?P<kind>organisation|organization|NGO|charity|association|trade" + _SP + r"+union|union|political" + _SP
    + r"+party|party|newspaper|company|firm|foundation|society|brokerage|group))(?![\w])"
)
_ACR_BEFORE_RE = re.compile(_SP + r"*\([^()\n]{1,40}\)" + _SP + r"*$")
# The words of an apposition that make the body private ("Liberty, a non-governmental human rights organisation").
_PRIVATE_MODS = frozenset({"non-governmental", "ngo", "charity", "charitable", "private", "voluntary", "independent",
                           "human", "rights", "campaigning", "religious", "political", "commercial", "limited",
                           "liability", "joint-stock", "trading", "family", "media", "publishing", "illegal",
                           "unlawful", "armed", "terrorist", "separatist", "criminal", "clandestine", "banned",
                           "brokerage", "insurance", "investment", "construction", "shipping"})
_PRIVATE_KINDS = frozenset({"ngo", "charity", "association", "union", "party", "newspaper", "company", "firm",
                            "foundation", "society", "organisation", "organization", "brokerage"})
_COLLECTIVE_WORDS = frozenset({"company", "companies", "group", "firm", "undertaking", "undertakings", "subsidiary",
                               "subsidiaries"})
_COLLECTIVE_RE = re.compile(
    r"[^.()\n]{0,40}\((?i:collectively|together|"
    r"hereinafter|hereafter)?,?" + _SP + r"*(?:(?i:referred" + _SP + r"+to" + _SP + r"+as|called)" + _SP + r"+)?(?:the" + _SP
    + r"+)?[“\"‘](?P<name>[A-Z][\w'’\-&]*(?:" + _SP + r"[A-Z&][\w'’\-&]*){0,4})[”\"’]\)"
)
_KIND_AFTER_RE = re.compile(r"(?<![\w])(?:compan(?:y|ies)|firms?|newspapers?|group" + _SP + r"+of" + _SP
                            + r"+companies)(?![\w])")
_KIND_AFTER_WORDS = frozenset({"company", "companies", "firm", "firms", "newspaper", "newspapers", "group"})
_KIND_NAMES_BEFORE_RE = re.compile(
    r"(?<![\w])(?i:the)" + _SP + r"+(?P<n1>[A-Z][\w'’\-]*(?:" + _SP + r"[A-Z][\w'’\-]*){0,2})(?:" + _SP + r"+and" + _SP
    + r"+(?P<n2>[A-Z][\w'’\-]*(?:" + _SP + r"[A-Z][\w'’\-]*){0,2}))?" + _SP + r"+$"
)
_MEMBER_WORDS = frozenset({"member", "members", "membership", "militant", "militants", "supporter", "supporters",
                           "leader", "leaders", "activist", "activists"})
_MEMBER_RE = re.compile(_SP + r"+of" + _SP + r"+the" + _SP + r"+(?P<name>[A-Z]{2,}(?:[\-/][A-Z][\w]*)*)(?![\w])")
# The expansion of an acronym in brackets: "the PKK (the Kurdistan Workers' Party)", "the Dev-Yol (Revolutionary
# Way)", "the Union of Kestrel Workers (UKW)".
_EXPANSION_RE = re.compile(r"" + _SP + r"*\((?:the" + _SP + r"+|[“\"])?(?P<exp>[A-Z][^()\n]{1,80}?)[”\"]?\)")
# Head words of a public body: never masked as a private body (AMENDMENT_01 state-body list, the court words and the
# public services of the Court's judgments).
_PUBLIC_HEADS = frozenset("""
    ministry minister government prosecutor prosecution procurator police gendarmerie army parliament assembly
    municipality prefecture directorate commission council republic governor state authority administration
    registry ombudsman inspectorate department committee court courts tribunal office agency board service bureau
    navy force forces regiment brigade battalion command headquarters station prison prisons hospital university
    school college institute centre center academy treasury customs revenue kingdom governorship constabulary
    garrison house senate chamber embassy consulate
""".split())


def _public_name(words: list[str]) -> bool:
    return any(_low(w.rstrip(".")) in _PUBLIC_HEADS for w in words)


def _body_ok(name: str, strong: bool = False) -> bool:
    b = _bundle()
    words = re.findall(r"[^\W\d_][\w'’\-/]*", name)
    if not words or _public_name(words):
        return False
    low0 = _low(words[0])
    if low0 in b.stopwords or low0 in b.months_days or low0 in _COURTESY_LOW:
        return False
    if not strong and len(words) == 1 and not words[0].isupper() and (_english_word(words[0])
                                                                      or _TREATY_ADJ_LIKE.fullmatch(words[0])) \
            and not re.search(r"[\-/]", words[0]):
        return False  # "the newspaper Today", "the Swedish company": an ordinary word or an adjective alone stays
    if all(_low(w) in b.places for w in words):
        return False
    return True


def _trim_name(text: str, s: int, e: int) -> int:
    """The end of a body name without a trailing connector or possessive."""
    while True:
        m = re.search(r"(?:" + _SP + r"(?:of|and|for|the|de|du|des|i|og|y))$", text[s:e])
        if not m:
            break
        e = s + m.start()
    return e


_ORG_GATE_RE = re.compile(r"(?i)organi[sz]ation|part(?:y|ies)|movement|front|group|association|union|compan|firm"
                          r"|newspaper|daily|weekly|magazine|periodical|channel|station|agency|publish|bank|foundation"
                          r"|societ|federation|NGO|club|shop|store|charit|undertaking|subsidiar|brokerage")


_KIND_WORDS = frozenset({"organisation", "organization", "party", "movement", "front", "group", "association", "union",
                         "company", "firm", "newspaper", "daily", "weekly", "magazine", "periodical", "channel",
                         "station", "agency", "house", "publisher", "bank", "foundation", "society", "federation",
                         "confederation", "club", "shop", "store", "charity"})
_KIND_PAIRS = {"station": "radio", "agency": "news", "house": "publishing"}


class _Kind:
    """A kind noun found in the word index: ``start()``, ``end()`` and ``group("kind")`` like a match."""

    __slots__ = ("_s", "_e", "_k")

    def __init__(self, s: int, e: int, k: str):
        self._s, self._e, self._k = s, e, k

    def start(self) -> int:
        return self._s

    def end(self) -> int:
        return self._e

    def group(self, _name: str = "kind") -> str:
        return self._k


def _org_kinds(text: str, words: list) -> list:
    out = []
    prev = None
    for ws, we, w in words:
        if w in _KIND_WORDS:
            need = _KIND_PAIRS.get(w)
            if need is not None:
                if prev is None or prev[2] != need:
                    prev = (ws, we, w)
                    continue
                out.append(_Kind(prev[0], we, need + " " + w))
            else:
                out.append(_Kind(ws, we, w))
        prev = (ws, we, w)
    if "NGO" in text:
        out.extend(_Kind(m.start(), m.end(), "NGO") for m in re.finditer(r"(?<![\w])NGO(?![\w])", text))
    return out


def _orgs(text: str, out: list, words: list) -> None:
    low_text = None
    found: list[tuple[int, int]] = []
    if _ORG_GATE_RE.search(text):
        for k in _org_kinds(text, words):
            if _ORG_ARTICLE_BEFORE_RE.search(text, max(0, k.start() - 60), k.start()) is None:
                continue
            m = _ORG_NAME_AFTER_RE.match(text, k.end())
            if m is None:
                continue
            s, e = m.start("name"), _trim_name(text, m.start("name"), m.end("name"))
            name = text[s:e]
            first = _low(name.split()[0]) if name.split() else ""
            if first in _ORG_NOT_NAMES or not _body_ok(name, strong=bool(m.group("q")) or " " not in name and
                                                       not _english_word(name) or k.group("kind").lower() in (
                                                           "organisation", "organization", "ngo", "newspaper",
                                                           "magazine", "party", "association", "union", "foundation",
                                                           "society", "movement", "front")):
                continue
            found.append((s, e))
            x = _EXPANSION_RE.match(text, e)
            if x is not None and _body_ok(x.group("exp")):
                found.append((x.start("exp"), _trim_name(text, x.start("exp"), x.end("exp"))))
        for m in _ORG_AFTER_RE.finditer(text):
            mods = {w.lower() for w in re.findall(r"[\w\-]+", m.group("mods"))}
            kind = m.group("kind").lower().split()[-1]
            if not (mods & _PRIVATE_MODS or kind in _PRIVATE_KINDS) or mods & {"public", "state", "governmental",
                                                                                "statutory", "government"}:
                continue
            e = m.start()
            acr = _ACR_BEFORE_RE.search(text, max(0, e - 48), e)
            if acr is not None:
                e = acr.start()
            while e > 0 and text[e - 1] in " \u00a0":
                e -= 1
            s = _name_back(text, e, True, max_words=10)
            if s is None or s >= e:
                continue
            if _body_ok(text[s:e], strong=True):
                found.append((s, e))
                if acr is not None:
                    a = re.search(r"[“\"]?(?P<a>[A-Z][A-Za-z]*[A-Z](?:[\-/][A-Z][\w]*)*)[”\"]?\)", acr.group(0))
                    if a is not None:
                        found.append((acr.start() + a.start("a"), acr.start() + a.end("a")))
        # a company or a group named in a definition ("a group of companies (collectively, "Blackspur")"), and the
        # companies named before their kind ("the Matra and Hachette companies", "the Quellbach company")
        for m in (_COLLECTIVE_RE.match(text, we) for ws, we, w in words if w in _COLLECTIVE_WORDS):
            if m is None:
                continue
            if _body_ok(m.group("name"), strong=True):
                found.append((m.start("name"), m.end("name")))
        for k in (_KIND_AFTER_RE.match(text, ws) for ws, we, w in words if w in _KIND_AFTER_WORDS):
            if k is None:
                continue
            m = _KIND_NAMES_BEFORE_RE.search(text, max(0, k.start() - 90), k.start())
            if m is None:
                continue
            for n in ("n1", "n2"):
                if m.group(n) and _body_ok(m.group(n)):
                    found.append((m.start(n), m.end(n)))
    if "of the" in text:
        for m in (_MEMBER_RE.match(text, we) for ws, we, w in words if w in _MEMBER_WORDS):
            if m is None:
                continue
            g = m.group("name")
            if g in _NOT_CAP_INITIALS or g.lower() in _bundle().acronyms or _ROMAN_RE.fullmatch(g):
                continue
            x = _EXPANSION_RE.match(text, m.end())
            if x is not None and not _body_ok(x.group("exp")):
                continue  # "members of the NBI (National Board of ...)": a public body
            found.append((m.start("name"), m.end("name")))
            if x is not None:
                found.append((x.start("exp"), _trim_name(text, x.start("exp"), x.end("exp"))))
    if not found:
        return
    # the acronym declared after a full name ("the Union of Kestrel Workers (UKW)")
    for s, e in list(found):
        x = re.compile(_SP + r"*\([“\"]?(?P<acr>[A-Z][A-Za-z]*[A-Z](?:[\-/][A-Z][\w]*)*)[”\"]?\)").match(text, e)
        if x is not None and " " in text[s:e]:
            found.append((x.start("acr"), x.end("acr")))
    # every other use in the text of an acronym or a one-word name found here ("the PKK", "Dev-Yol"), and the
    # expansion in brackets after such a use ("the PKK (the Kurdistan Workers' Party)")
    short = {text[s:e] for s, e in found if " " not in text[s:e] and len(text[s:e]) >= 3}
    if short:
        alt = re.compile(r"(?<![\w\-/])(?:" + "|".join(sorted(map(re.escape, short), key=len, reverse=True))
                         + r")(?![\w\-/])")
        for m in alt.finditer(text):
            found.append((m.start(), m.end()))
            x = _EXPANSION_RE.match(text, m.end())
            if x is not None and _body_ok(x.group("exp")) and len(x.group("exp").split()) >= 2:
                found.append((x.start("exp"), _trim_name(text, x.start("exp"), x.end("exp"))))
    for s, e in found:
        if e > s:
            out.append((s, e, "ORG", "named_body"))


# ---------------------------------------------------------------------------
# Entry points
# ---------------------------------------------------------------------------

def rule_spans(text: str) -> list[tuple[int, int, str, str]]:
    """(start, end, kind, rule) of the rules above. Overlaps are left to the masker's resolver."""
    out: list[tuple[int, int, str, str]] = []
    known: set[str] = set()
    _title_initials(text, out, known)
    if "." in text:
        _trailing_initial(text, out)
    _context_initials(text, out, known)
    words = _lower_words(text)
    _appositions(text, out, words)
    _defined_parties(text, out)
    _composition(text, out)
    _judges_roles_families(text, out, words)
    _firms(text, out, words)
    _orgs(text, out, words)
    return [x for x in out if x[1] > x[0]]


def person_spans(text: str) -> list[tuple[int, int, str]]:
    """The PERSON spans of :func:`rule_spans`: (start, end, rule)."""
    return [(s, e, r) for s, e, k, r in rule_spans(text) if k == "PERSON"]
