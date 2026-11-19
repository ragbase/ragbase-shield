"""v0.4.5, English person names, kind (c): first names missing from the English list.

- the English list gets a "broad" section built from the Faker person lists (MIT License) by
  ``bench/tools/build_en_first_names_broad.py``: first names common in the UK, Ireland, the US and New Zealand
  (Irish, Maori, Polish, Lithuanian, Romanian, Spanish, Ghanaian...), 4+ letters, ordinary English words and legal
  Latin dropped;
- structure: a capitalised word right before the surname of a known person is a given name of that family
  (``en_people.names_before_surname``); a first name that is also a common word, a month or a modal ("Will",
  "June", "April") is a name after a courtesy title before a surname, or before a name particle ("April van Loon");
  a person after a label whose value is a person ("Counsel:", "Witness:") or after "/s/" (US conformed signature);
- the same common-word first names alone stay words: "in June", "Will you".

Invented data only.
"""
from __future__ import annotations

from ragbase_shield.engine import Masker, MemoryStore
from ragbase_shield.engine import locale as lc


def _run(texts: list[str], lang: str = "en") -> tuple[str, list[str]]:
    m = Masker(MemoryStore(locale=lang), locale=lang, use_ner=False)
    res = None
    for t in texts:
        res = m.mask(t)
    last = texts[-1]
    return res.text, [last[s.start:s.end] for s in res.spans if s.kind == "PERSON"]


def test_broad_first_names_are_known():
    b = lc.bundle("en")
    for name in ("Wiremu", "Aroha", "Tamati", "Anahera", "Aoibheann", "Muireann", "Fearghal", "Przemyslaw",
                 "Bozena", "Vytautas", "Aurelija", "Ovidiu", "Akua", "Kwasi", "Eustaquio"):
        assert lc.is_first_name(name, b), name


def test_broad_list_keeps_words_and_codes_out():
    b = lc.bundle("en")
    for word in ("lex", "durante", "iban", "ratio", "bona"):
        assert not lc.is_first_name(word, b, strong=True), word


def test_person_with_a_broad_first_name_is_masked():
    out, persons = _run(["The lease was signed by Przemyslaw Kowalczyk-Brant and Aroha Tewhatu on 2 May 2026."])
    assert "Przemyslaw Kowalczyk-Brant" in persons and "Aroha Tewhatu" in persons


def test_iban_label_is_not_a_person():
    out, persons = _run(["Bank details\nIBAN: GB82 WEST 1234 5698 7654 32\nAccount name: Client account\n"])
    assert "IBAN" not in persons and "IBAN:" in out


def test_legal_latin_is_not_a_person():
    out, persons = _run(["The Lex Mercatoria and the rule Durante Absentia were discussed by counsel."])
    assert not persons


def test_given_name_before_a_known_surname():
    out, persons = _run(["Mr Ivor Treloar attended the site meeting.",
                         "Orsolwen Treloar, his sister, sent the photographs."])
    assert "Orsolwen Treloar" in persons


def test_given_name_before_a_known_surname_in_capitals():
    out, persons = _run(["Mr Ivor Treloar attended the site meeting.",
                         "IN THE MATTER OF ORSOLWEN TRELOAR (a child)"])
    assert "ORSOLWEN TRELOAR" in persons


def test_word_before_a_known_surname_that_is_not_a_name():
    out, persons = _run(["Mr Ivor Treloar attended the site meeting.",
                         "Contacting Treloar was hard. Treloar Hedges Ltd sent a quote. Under Treloar's plan "
                         "the hedge stays. Trevance Treloar & Co act for the buyer."])
    assert "Contacting Treloar" not in persons
    assert all(not p.startswith(("Under", "Trevance", "Contacting")) for p in persons)


def test_common_word_first_name_after_a_courtesy_title():
    out, persons = _run(["The agents were Mr Will Thornbury and Mrs June de Vere."])
    assert "Will Thornbury" in persons and "June de Vere" in persons


def test_month_first_name_before_a_particle():
    out, persons = _run(["My aunt (April van Loon) can have the children on the 24th."])
    assert "April van Loon" in persons


def test_month_and_modal_alone_stay_words():
    out, persons = _run(["The agents were Mr Will Thornbury and Mrs June de Vere.",
                         "The hearing is in June. Will you call the court? Can June attend? The client thinks Will "
                         "agrees."])
    assert "The hearing is in June." in out and "Will you call" in out
    assert "Will" in persons  # mid-sentence, capitalised: the known person


def test_person_after_a_counsel_label_and_a_signature():
    out, persons = _run(["Counsel: Clemency Varnaby-Quist, Quayside Chambers\n"
                         "Witness: Ifeoluwa Tarrant\n"
                         "                    /s/ Obiora Delancey-Webb\n"])
    assert {"Clemency Varnaby-Quist", "Ifeoluwa Tarrant", "Obiora Delancey-Webb"} <= set(persons)


def test_label_with_a_company_or_a_phrase_is_not_a_person():
    out, persons = _run(["Counsel: Senior Partner\nRespondent: Quillfern Holdings Ltd\nName: Renewal Notice\n"])
    assert not persons


def test_french_text_keeps_its_rules():
    out, persons = _run(["Le 3 mai, Maître Wiremu Tewhatu a plaidé pour la société Quillfern SAS devant le "
                         "tribunal judiciaire de Lyon."], lang="fr")
    assert "tribunal judiciaire de Lyon" in out
