"""0.4.5 (group "ids"): French guards of the English label rules, and "a number is masked whole or not at all"
for a labelled English number. Every value and name here is invented."""
from __future__ import annotations

from ragbase_shield.engine import Masker, MemoryStore
from ragbase_shield.engine import detectors as det

NEW = {"en_label_id", "vin", "uk_licence", "notary_ny"}


def new_cands(text, lang):
    return [text[c.start:c.end] for c in det.detect_candidates(text, lang=lang) if c.detector in NEW]


def test_french_texts_never_run_the_english_label_rules():
    texts = [
        "La société Brindel SARL (company number 07345612) a signé ; passeport n° 12AB34567.",
        "Le véhicule (VIN 1M8GDM9AXKP042788, immatriculation AB-123-CD) appartient à Mme Lorvain.",
        "Login : jlorvain ; titre de propriété n° 4512 ; sort code 40-11-62 ; acc. 31926819.",
        "Carte Visa ending 5521 (exp. 11/27), permis MORGA753116SM9IJ.",
    ]
    for t in texts:
        assert new_cands(t, "fr") == [], t


def test_french_masking_does_not_use_the_english_rules():
    text = ("Le contrat est conclu avec la société Brindel SARL, company number 07345612, et le véhicule "
            "porte le numéro VIN 1M8GDM9AXKP042788.")
    m = Masker(MemoryStore(locale="fr"), locale="fr", language="fr", use_ner=False)
    out = m.mask(text).text
    assert "07345612" in out and "1M8GDM9AXKP042788" in out


def test_english_labelled_number_is_selected_whole():
    # 0.4.4 masked only the tail of "07-1234567" (keyed-line rule of detectors_ids); the labelled whole value is
    # longer, so the selection keeps it and drops the tail
    text = "Client tax ID:    07-1234567\nBilling partner:  Nell Arrowby"
    sel = [(c.kind, text[c.start:c.end]) for c in det._select(c for c in det.detect_candidates(text, lang="en") if c.valid)]
    assert ("ID_CODE", "07-1234567") in sel
    assert not any(v != "07-1234567" and v in "07-1234567" for _k, v in sel)
