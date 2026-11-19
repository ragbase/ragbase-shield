"""v0.4.5 merge: two speed changes give the same masked output as the plain code.

1. The English birth-date rule first looks for a label word ("birth", "DOB", "born", "b.") in the lower-case text
   and runs its long pattern only when one is there.
2. The French-text check of the English id detectors keeps the answer for the last text (both detectors ask it for
   the same text). The answer of one text must never be given for another text, also with threads.

Each test compares the fast path with the plain path (hint list that always matches, cache emptied before each
call). Invented data only.
"""
from __future__ import annotations

import threading

import pytest

from ragbase_shield.engine import Masker, MemoryStore
from ragbase_shield.engine import detectors as D
from ragbase_shield.engine import detectors_en_ids as I

EN_TEXTS = [
    "Claimant: Mr Torven Aldiss, date of birth 4 March 1981, of 22 Pelham Rise, Leeds LS6 2QT.",
    "DOB: 11/09/1980. NI number QQ 12 34 56 C. Client ID 557102.",
    "Ms Ilsa Brannock (born 1977) and Mr Kade Brannock (b. 1975) were married in 2004.",
    "Dates of birth: 03/10/1977 and 11/09/1980 and 2 May 1983.",
    "Women born in 1953 reach pension age later. The firm was born in 2015.",
    "D.O.B. 12.07.1969 | Year of birth: 1969 | Birth-date: 1969-07-12",
    "BIRTH DATE: 14 FEBRUARY 1990. DATE OF BİRTH: 1 May 1990. Year of bırth 1991.",
    "The tenant, Mr Rafe Quillon, pays rent of GBP 1,250 each month to the landlord.",
    "Index No. 604417/2027, Supreme Court of the State of New York. Matter no. MX/LIT/5521.",
    "Account no. 30449812, sort code 20-45-77. Passport no. 512398746. Driver licence QUILL801129R99AB.",
    "",
    "date of birth",
]
FR_TEXTS = [
    "Madame Clémence Morvandiau, née le 14 mars 1979 à Lille, demeurant 14 rue des Glycines, 59300 Valenciennes.",
    "Le client n° 558213 de la société Lambretti Conseil SAS, SIREN 552 100 554, a réglé la facture.",
    "M. Ugo Ferracci-Daubel, date de naissance : 02/05/1971, numéro de compte 30449812.",
    "Pièce n° 4 : courriel du 3 mars 2025 de Me Ivernel à Mme Soubise (dossier RG 24/01234).",
]


def _plain(monkeypatch):
    monkeypatch.setattr(D, "_EN_DOB_HINTS", ("",))  # "" is in every text: the long pattern always runs
    real = I._french_text

    def no_cache(text):
        I._LAST_FRENCH[0] = None
        return real(text)

    monkeypatch.setattr(I, "_french_text", no_cache)


def _masked(lang, texts):
    m = Masker(MemoryStore(locale=lang), locale=lang, use_ner=False)
    out = []
    for t in texts:
        r = m.mask(t)
        out.append((r.text, [(s.start, s.end, s.kind) for s in r.spans]))
    return out


@pytest.mark.parametrize("text", EN_TEXTS + FR_TEXTS)
def test_birthdate_hint_gives_the_same_candidates(text, monkeypatch):
    fast = list(D._find_birthdate_en(text))
    monkeypatch.setattr(D, "_EN_DOB_HINTS", ("",))
    assert list(D._find_birthdate_en(text)) == fast


def test_turkish_i_label_still_runs_the_pattern():
    text = "DATE OF BİRTH: 1 May 1990."
    assert [c.kind for c in D._find_birthdate_en(text)] == ["BIRTHDATE"]


@pytest.mark.parametrize("lang, texts", [("en", EN_TEXTS), ("fr", FR_TEXTS), ("en", FR_TEXTS), ("fr", EN_TEXTS)])
def test_masked_output_same_with_and_without_the_speed_changes(lang, texts, monkeypatch):
    fast = _masked(lang, texts)
    _plain(monkeypatch)
    assert _masked(lang, texts) == fast


def test_french_cache_never_answers_for_another_text():
    fr = "Madame Clémence Morvandiau, née le 14 mars 1979, demeurant à Valenciennes, a écrit à la société."
    en = "Mr Torven Aldiss, née Brannock, signed the lease of the café on 4 March 2021 with his solicitor."
    want = {}
    for t in (fr, en):
        I._LAST_FRENCH[0] = None
        want[t] = I._french_text(t)
    assert want[fr] is True and want[en] is False
    for t in (fr, en, en, fr, fr, en):
        assert I._french_text(t) is want[t]
    # same characters, another string object: answered again, and the answer is the same
    copy = "".join(list(fr))
    assert copy is not fr and I._french_text(copy) is want[fr]


def test_french_cache_is_safe_with_threads():
    fr = "Madame Clémence Morvandiau, née le 14 mars 1979, demeurant à Valenciennes, a écrit à la société."
    en = "Mr Torven Aldiss, née Brannock, signed the lease of the café on 4 March 2021 with his solicitor."
    want = {fr: True, en: False}
    wrong = []

    def work(texts):
        for _ in range(400):
            for t in texts:
                if I._french_text(t) is not want[t]:
                    wrong.append(t)

    threads = [threading.Thread(target=work, args=((fr, en) if i % 2 else (en, fr),)) for i in range(6)]
    for th in threads:
        th.start()
    for th in threads:
        th.join()
    assert wrong == []
