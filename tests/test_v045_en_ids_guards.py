"""0.4.5 (group "ids"): French guards of the English label rules. The English rules run only on a text detected
as English, and never on a text with French accented letters that reads as French, even when the language falls
back to an English locale default. Every value and name here is invented."""
from __future__ import annotations

import pytest

from ragbase_shield.engine import Masker, MemoryStore
from ragbase_shield.engine import detectors as det
from ragbase_shield.engine import detectors_en_ids as en_ids

NEW = {"en_label_id", "vin", "uk_licence", "notary_ny"}

FRENCH = [
    "La société Brindel SARL (company number 07345612) a signé ; passeport n° 12AB34567.",
    "Le véhicule (VIN 1M8GDM9AXKP042788, immatriculation AB-123-CD) appartient à Mme Lorvain.",
    "Login : jlorvain ; titre de propriété n° 4512 ; sort code 40-11-62 ; acc. 31926819.",
    "Carte Visa ending 8806 (exp. 11/27) réglée, permis PRICE705127AB9CD.",
]


@pytest.mark.parametrize("text", FRENCH)
def test_french_texts_never_run_the_english_label_rules(text):
    assert [c for c in det.detect_candidates(text, lang="fr") if c.detector in NEW] == []
    # called directly, the rules also stand down on a French text
    assert list(en_ids.find_en_labelled_ids(text)) == []
    assert list(en_ids.find_en_shaped_ids(text)) == []


def test_french_masking_does_not_use_the_english_rules():
    text = ("Le contrat est conclu avec la société Brindel SARL, company number 07345612, et le véhicule "
            "porte le numéro VIN 1M8GDM9AXKP042788.")
    m = Masker(MemoryStore(locale="fr"), locale="fr", language="fr", use_ner=False)
    out = m.mask(text).text
    assert "07345612" in out and "1M8GDM9AXKP042788" in out


def test_french_sentence_under_english_locale_and_auto_language():
    # detect_language finds this mixed sentence unsure and falls back to the English locale default; the
    # English rules must still stand down: the sort code stays as 0.4.4 left it
    text = "Le compte acc. 31926819 a été ouvert à Londres (sort code 40-11-62)."
    m = Masker(MemoryStore(locale="en"), locale="en", language="auto", use_ner=False)
    out = m.mask(text).text
    assert "40-11-62" in out


def test_english_text_with_one_accent_still_runs():
    text = "The café owner, Hollins Vale Ltd (company number 06417238), signed the lease in London."
    assert ("ID_CODE", "06417238") in [(c.kind, text[c.start:c.end]) for c in en_ids.find_en_labelled_ids(text)]
