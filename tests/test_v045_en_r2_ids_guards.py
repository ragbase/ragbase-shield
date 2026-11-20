"""0.4.5 round 2 (group "ids"): French cannot move, the canary is the 0.4.4 one, and the new rules stay fast.

Guards: every round 2 detector carries ``langs = ("en",)`` and ``canary = False``; it stands down on a text with
French accents that reads as French; the "same id again" rule runs only for English text. Examples invented."""
from __future__ import annotations

import time

from ragbase_shield.engine import Masker, MemoryStore
from ragbase_shield.engine import detectors as det
from ragbase_shield.engine import detectors_en_ids as eid
from ragbase_shield.engine import detectors_en_ids_r2 as r2

R2_DETECTORS = tuple(r2.DETECTORS_EN_IDS_R2) + (eid.find_en_labelled_ids_r2,)
R2_NAMES = {"en_reg_bracket", "en_bank_bracket", "en_account_ending", "en_plate", "en_acas", "en_recorder",
            "en_table_record", "en_issuer_no", "en_handle", "en_domain", "en_repeat_id", "en_charity_no"}

FRENCH = [
    "Le bien figure au folio 48211 du registre ; l'acte a été publié sous le n° 2016-0558120 au service de la "
    "publicité foncière, déposé le 3 mars 2016.",
    "Société Kervalec SARL (RCS Rennes 812 345 678), compte bancaire se terminant par 4410, véhicule immatriculé "
    "AB-123-CD, date de naissance : 12/03/1981.",
    "Le notaire a reçu l'acte (Document No. 2021-0100456) ; la licence n° 10344771 a été transférée à la société.",
]


def masked(text: str, lang: str) -> str:
    return Masker(MemoryStore(locale=lang), locale=lang, language=lang, use_ner=False).mask(text).text


def test_every_round2_detector_is_english_only_and_out_of_the_canary():
    for f in R2_DETECTORS:
        assert getattr(f, "langs", None) == ("en",), f
        assert getattr(f, "canary", True) is False, f
        assert f in det.DETECTORS


def test_french_text_gets_no_round2_candidate():
    for text in FRENCH:
        for lang in ("fr", None):
            got = {c.detector for c in det.detect_candidates(text, lang=lang)}
            assert not got & R2_NAMES, (lang, got)
        for f in R2_DETECTORS:  # called directly: a French text with accents stands down
            assert list(f(text)) == [], f


def test_french_masking_ignores_the_english_cues():
    out = masked(FRENCH[2], "fr")
    assert "2021-0100456" in out and "10344771" in out, out


def test_repeat_rule_runs_only_for_english():
    text = "Kestrel Joinery Ltd (SC612345) and later SC612345 again."
    fr = [c for c in det.detect_candidates(text, lang="fr") if c.detector == "en_repeat_id"]
    en = [c for c in det.detect_candidates(text, lang="en") if c.detector == "en_repeat_id"]
    assert fr == [] and len(en) == 1


def test_round2_rules_are_fast_on_long_and_hostile_text():
    text = ("Document No. " + ". " * 4000 + "\n" + "x" * 20000 + " account ending " + " " * 20000
            + "Ltd (" * 3000 + "APN " + "1-" * 5000 + "domain " + "a." * 5000 + "\n")
    text += ("The tenant paid the rent on time and the landlord kept the deposit in the scheme. " * 3000)
    t = time.perf_counter()
    for f in R2_DETECTORS:
        list(f(text))
    det.detect_candidates(text, lang="en")
    assert time.perf_counter() - t < 6.0
