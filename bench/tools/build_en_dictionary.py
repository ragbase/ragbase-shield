"""Build ``engine/lexicon/en_dictionary.txt.gz``: ordinary English words for the cross-dossier canary (v0.4.5).

Why: the last canary of the service (``Service._guard_full``) replaces a value of another dossier that it finds in a
text. When a rule had registered an ordinary word as a one-word name ("Base" from "Base salary", "Premium"), the
canary replaced the word "base" or "premium" in every later dossier and made it a name there too, so one false name
spread to every later dossier. English writes a name with a capital: an ordinary English word written in lower case
in English prose is the word, not the name. The canary needs to know which words are ordinary English words. The
word lists of Shield (``en_common_words.txt``, about 2,000 words) are too short for that ("base", "premium",
"practice", "ledger" are not in them).

Source: Webster's Second International Dictionary (1934), the word list that FreeBSD and macOS ship as
``/usr/share/dict/web2`` (234,936 words; its README says the 1934 copyright has lapsed: public domain).

Rules:
- only the entries written all in lower case a to z (a capitalised entry is a proper name), 4 letters or more;
- dropped: every first name of ``en_first_names.txt`` (all sections, both sides of the nickname pairs), every
  entry of ``/usr/share/dict/propernames`` (folded), and the frequent surnames of ``en_frequent_surnames.txt``:
  a lower-case first name or a frequent surname must still be caught by the canary;
- output: sorted, one word per line, gzip. The service searches it with a binary search on the bytes (no set in
  memory). Plural and verb endings are read at run time (``en_cross_guard.dictionary_word``).

Usage (run by a maintainer, never at run time)::

    python bench/tools/build_en_dictionary.py [--web2 /usr/share/dict/web2] [--propernames /usr/share/dict/propernames]
"""
from __future__ import annotations

import argparse
import gzip
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LEXICON = ROOT / "src" / "ragbase_shield" / "engine" / "lexicon"
OUT = LEXICON / "en_dictionary.txt.gz"
SURNAMES = Path(__file__).resolve().parent / "en_frequent_surnames.txt"
_WORD = re.compile(r"[a-z]{4,}")


def first_names() -> set[str]:
    out: set[str] = set()
    for line in (LEXICON / "en_first_names.txt").read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        body = line.split("\t")[0]
        for part in body.split("="):
            part = part.strip().lower()
            if part:
                out.add(part)
    return out


def surnames() -> set[str]:
    return {ln.strip() for ln in SURNAMES.read_text(encoding="utf-8").splitlines()
            if ln.strip() and not ln.startswith("#")}


def build(web2: Path, propernames: Path) -> list[str]:
    drop = first_names() | surnames()
    if propernames.is_file():
        drop |= {ln.strip().lower() for ln in propernames.read_text(encoding="utf-8").splitlines() if ln.strip()}
    words = set()
    for ln in web2.read_text(encoding="utf-8").splitlines():
        w = ln.strip()
        if _WORD.fullmatch(w) and w not in drop:
            words.add(w)
    return sorted(words)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--web2", default="/usr/share/dict/web2")
    ap.add_argument("--propernames", default="/usr/share/dict/propernames")
    a = ap.parse_args()
    words = build(Path(a.web2), Path(a.propernames))
    data = ("\n".join(words) + "\n").encode("ascii")
    OUT.write_bytes(gzip.compress(data, compresslevel=9, mtime=0))
    print(f"{len(words)} words -> {OUT} ({OUT.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
