"""Rebuild the ``# [broad]`` section of ``engine/lexicon/en_first_names.txt`` (v0.4.5).

Why: the English first names came from the US Census 1990 plus a short hand-written supplement. Names that are
common in the UK, Ireland and the US today (Irish, Polish, Spanish, Portuguese, Romanian, Indian, Ghanaian, Maori
and other names) were missing, so a person with such a first name was left readable.

Source: the person-name lists of the Faker package (https://github.com/joke2k/faker, MIT License, version 10.0.0
used for this build). Faker credits its lists in each provider file, for example the Northern Ireland Statistics and
Research Agency baby names (en_IE), the New Zealand Department of Internal Affairs baby names (en_NZ) and national
name statistics for the other countries. Only the first-name lists are read (never the surnames).

Usage (run by a maintainer, never at run time; the library makes no network calls)::

    python bench/tools/build_en_first_names_broad.py <path of the folder that holds the faker package>
        [--words /usr/share/dict/words]

Rules:
- locales: the English-speaking ones and the main languages of people who live in the UK, Ireland and the US
  (see ``LOCALES``); a locale missing from the installed Faker is skipped and named in the output;
- each name is folded (lower case, no accents) and kept only when it is written in Latin letters (a to z, with an
  inner hyphen or apostrophe), has at least 4 letters (3-letter entries of the sources are often abbreviations:
  "lex", "sys", "irl") and is not already in the other sections of the file;
- a word of legal Latin (the maxims and phrases of English legal writing, as listed in OSCOLA and in legal
  dictionaries: "durante", "lata", "ratio"...) is dropped (``LEGAL_LATIN``);
- a name that is also an ordinary English word is dropped: the English word lists of Shield (stop words, months,
  vocabulary, legal terms, roles, places, titles, and since the merge review also the surname-like common words
  of the [common] section, "Wells", "Mills", "Burns", plus ``EXTRA_WORDS``) and, when ``--words`` is given, every lower-case entry of that
  word list (on macOS and most Linux systems /usr/share/dict/words, Webster's Second International, public domain);
- a name that is also the name of a place is dropped (v0.4.5 review): the Shield place list (the [places] section of
  en_common_words.txt) and the one-word place names of the Faker address lists of the same package (countries,
  counties, states, provinces and cities of the en, en_GB, en_IE, en_US, en_AU, en_CA, en_IN and en_NZ locales):
  "Essex", "Mayo" are counties, not first names in an English legal text;
- a name of 3 letters is kept only when at least two locales other than the plain "en" list give it (two national
  name lists confirm it is a name, not an abbreviation such as "sys" or "irl"), and it is no English word;
- a frequent surname of the US Census 2010 and of England and Wales (``en_frequent_surnames.txt``: "rogers",
  "sullivan", "thompson", "webb") is dropped (round 2 of 0.4.5, S4 follow-up): such a word after a title or in a
  signature is a surname, and as a "first name" it made a surname-first reading of the name;
- a name whose SHA-256 (of the folded name, UTF-8) is in ``en_first_names_dropped.sha256`` is dropped: the names
  that the maintainer dropped by hand from the other sections are kept out of this section too, so a rebuild never
  adds them back (N3). The names are stored as hashes only;
- sex column: F or M when the name is only in the female or male list of the sources, U otherwise.

``--filter-only`` applies the drop rules (frequent surnames, hashes) to the present [broad] section, without Faker.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib
import re
import sys
import unicodedata
from pathlib import Path

LEXICON = Path(__file__).resolve().parents[2] / "src" / "ragbase_shield" / "engine" / "lexicon"
OUT = LEXICON / "en_first_names.txt"
TOOLS = Path(__file__).resolve().parent
SURNAMES = TOOLS / "en_frequent_surnames.txt"
DROPPED = TOOLS / "en_first_names_dropped.sha256"
LOCALES = (
    "en", "en_US", "en_GB", "en_IE", "ga_IE", "en_NZ", "en_IN", "hi_IN", "ta_IN", "pl_PL", "es", "es_ES", "es_MX",
    "es_CO", "pt_PT", "pt_BR", "it_IT", "ro_RO", "lt_LT", "lv_LV", "tr_TR", "tw_GH", "de_DE", "nl_NL", "fr_FR",
    "cs_CZ", "hr_HR", "hu_HU", "sl_SI", "fi_FI", "sv_SE", "no_NO", "dk_DK", "et_EE", "id_ID",
)
PLACE_LOCALES = ("en", "en_GB", "en_IE", "en_US", "en_AU", "en_CA", "en_IN", "en_NZ")
PLACE_ATTRS = ("countries", "counties", "states", "provinces", "cities")
SECTION = "broad"
HEADER = (
    "# [broad]\n"
    "# v0.4.5: first names from the Faker package person lists (MIT License), locales {locales}.\n"
    "# Folded, Latin letters only, 4+ letters (3 letters when two national lists give the name), not already above;\n"
    "# ordinary English words, legal Latin and place names (Shield places, Faker address lists) dropped; surname-like\n"
    "# common words and metro, ties, indie dropped after the merge review (filter pass, same rule as the script);\n"
    "# frequent surnames (bench/tools/en_frequent_surnames.txt) and the hand-dropped names of\n"
    "# bench/tools/en_first_names_dropped.sha256 dropped (round 2 of 0.4.5).\n"
    "# Rebuilt with bench/tools/build_en_first_names_broad.py.\n"
)
_NAME_RE = re.compile(r"[a-z]+(?:['\-][a-z]+)*")
# Words of legal Latin that English legal text writes, sometimes with a capital (a heading, a citation).
LEGAL_LATIN = frozenset("""
    ab actus ad alia amicus animus anno bene bona capax causa caveat certiorari cetera conveniens contra corpus
    culpa curiae curiam dat decisis delegatus delicti dicta die doli dolus domini durante ejusdem emptor erga esse
    expressio facie facto ferenda fide fit forum functus generis gestionis gratis habeas habet hoc ibid imperii
    incapax infra initio injuria inter interveniens ipso ius jure jus lata lege lex lis litem loci locus major
    materiae mens meruit minima mutandis mutatis nemo nisi nocendi non noscitur novus nunc officio omnes pacta
    parte pendens per personae possidendi prima pro proferentem quantum qua quo quod rata ratio ratione rea res
    servanda sic sine situs sociis standi stare sui sunt supra temporis testandi tunc ultra unius versus vide vires
    vis viz volenti
""".split())


# English words that the word lists miss but that read as a word in business text ("NY Metro", "Indie label",
# "family ties"): never a first name of this section (v0.4.5 merge review, S4)
EXTRA_WORDS = frozenset({"metro", "ties", "indie"})


def _lines(path: Path) -> set[str]:
    if not path.is_file():
        return set()
    return {ln.strip() for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip() and not ln.startswith("#")}


def frequent_surnames() -> set[str]:
    return _lines(SURNAMES)


def dropped_hashes() -> set[str]:
    return {h.lower() for h in _lines(DROPPED)}


def name_hash(name: str) -> str:
    return hashlib.sha256(name.encode("utf-8")).hexdigest()


def dropped(name: str, surnames: set[str], hashes: set[str]) -> bool:
    """True when a folded name must not be in the [broad] section (frequent surname or hand-dropped name)."""
    return name in surnames or name_hash(name) in hashes


def filter_only() -> None:
    """Apply the drop rules to the present [broad] section (no Faker needed)."""
    text = OUT.read_text(encoding="utf-8")
    head, _, body = text.partition("# [" + SECTION + "]")
    lines = body.splitlines()
    locales = ""
    m = re.search(r"locales (.*)\.$", lines[1] if len(lines) > 1 else "")
    if m:
        locales = m.group(1)
    rows = [ln for ln in lines if ln.strip() and not ln.startswith("#")]
    sur, hashes = frequent_surnames(), dropped_hashes()
    kept = [ln for ln in rows if not dropped(ln.split("\t")[0].strip(), sur, hashes)]
    OUT.write_text(head.rstrip("\n") + "\n\n" + HEADER.format(locales=locales) + "\n".join(kept) + "\n",
                   encoding="utf-8")
    print(f"[{SECTION}]: {len(rows) - len(kept)} names dropped, {len(kept)} kept")


def fold(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.strip().lower())
    text = "".join(c for c in text if not unicodedata.combining(c))
    return text.replace("œ", "oe").replace("æ", "ae").replace("ø", "o").replace("ł", "l").replace("đ", "d") \
        .replace("ß", "ss").replace("’", "'").replace("ı", "i")


def names_of(value) -> list[str]:
    if isinstance(value, dict):
        return list(value)
    if isinstance(value, (list, tuple)):
        return list(value)
    return []


def read_sections(text: str) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    cur = "default"
    for line in text.splitlines():
        s = line.strip()
        m = re.match(r"#\s*\[(\w+)\]", s)
        if m:
            cur = m.group(1)
            continue
        if s and not s.startswith("#"):
            out.setdefault(cur, []).append(s)
    return out


def english_words(extra: str | None) -> set[str]:
    words: set[str] = set()
    for fname in ("en_stopwords.txt", "en_common_words.txt", "en_whitelist.txt", "en_legal_forms.txt"):
        for sec, lines in read_sections((LEXICON / fname).read_text(encoding="utf-8")).items():
            for line in lines:
                for w in line.split():
                    words.add(fold(w))
    if extra:
        for line in Path(extra).read_text(encoding="utf-8", errors="replace").splitlines():
            w = line.strip()
            if w and w[0].islower():
                words.add(fold(w))
    return words


def place_names() -> set[str]:
    """One-word place names of the Faker address lists (multi-word places such as "Costa Rica" are skipped: their
    words alone are no place)."""
    out: set[str] = set()
    for loc in PLACE_LOCALES:
        try:
            prov = importlib.import_module("faker.providers.address." + loc).Provider
        except ImportError:
            continue
        for attr in PLACE_ATTRS:
            for v in names_of(getattr(prov, attr, ())):
                if isinstance(v, str) and len(v.split()) == 1:
                    out.add(fold(v))
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("faker_root", nargs="?", help="folder that holds the 'faker' package (a site-packages folder)")
    ap.add_argument("--words", default=None, help="an English word list, one word per line (lower-case = word)")
    ap.add_argument("--filter-only", action="store_true", help="apply the drop rules to the present section only")
    args = ap.parse_args()
    if args.filter_only:
        filter_only()
        return
    if not args.faker_root:
        ap.error("faker_root is needed unless --filter-only is given")
    sys.path.insert(0, args.faker_root)
    surnames, hashes = frequent_surnames(), dropped_hashes()
    text = OUT.read_text(encoding="utf-8")
    keep_part = text.split("# [" + SECTION + "]")[0].rstrip("\n") + "\n"
    have: set[str] = set()
    for sec, lines in read_sections(keep_part).items():
        for line in lines:
            name = line.split("\t")[0].split("=")[0].strip()
            if name:
                have.add(fold(name))
    stop = english_words(args.words) | place_names() | EXTRA_WORDS
    sex: dict[str, set[str]] = {}
    three_locales: dict[str, set[str]] = {}
    used, missing = [], []
    for loc in LOCALES:
        try:
            mod = importlib.import_module("faker.providers.person." + loc)
        except ImportError:
            missing.append(loc)
            continue
        prov = mod.Provider
        used.append(loc)
        for attr, s in (("first_names_female", "F"), ("first_names_male", "M"), ("first_names", "U"),
                        ("first_names_nonbinary", "U")):
            for raw in names_of(getattr(prov, attr, ())):
                if not isinstance(raw, str):
                    continue
                name = fold(raw)
                letters = sum(c.isalpha() for c in name)
                if not _NAME_RE.fullmatch(name) or letters < 3:
                    continue
                if name in have or name in stop or name in LEGAL_LATIN or dropped(name, surnames, hashes):
                    continue
                if letters == 3:
                    if loc != "en":
                        three_locales.setdefault(name, set()).add(loc)
                    if len(three_locales.get(name, ())) < 2:
                        continue
                sex.setdefault(name, set()).add(s)
    rows = []
    for name in sorted(sex):
        got = sex[name] - {"U"}
        rows.append(f"{name}\t{got.pop() if len(got) == 1 else 'U'}")
    OUT.write_text(keep_part + "\n" + HEADER.format(locales=", ".join(used)) + "\n".join(rows) + "\n",
                   encoding="utf-8")
    print(f"wrote {len(rows)} names to the [{SECTION}] section of {OUT}")
    if missing:
        print("locales not in this Faker:", ", ".join(missing))


if __name__ == "__main__":
    main()
