"""0.4.6, fixes of the round 3 review, group "pii" part B (``engine/en_short_names.py``,
``engine/detectors_pii_en.py``, ``vault.py`` ``Registry.open_all``): items P04, P06, P11, P14, P15, P16, P24, P25,
P26, P27 and P28 of HUB_REVIEW_TRIAGE.md.

Every value and name here is invented: names, firms and towns made up for these tests, US ZIP 99999, e-mail
domains under .example, phones in the Ofcom drama range, the card number of the public test range."""
from __future__ import annotations

import inspect
import re
import sys
import time

import pytest

from ragbase_shield.engine import Masker, MemoryStore
from ragbase_shield.engine import detectors as det
from ragbase_shield.engine import detectors_pii_en as pii
from ragbase_shield.engine import en_short_names as ens


def masked(text: str) -> str:
    return Masker(MemoryStore(locale="en"), locale="en", language="en", use_ner=False).mask(text).text


def names(text: str) -> list[tuple[str, str]]:
    return [(r, text[s:e]) for s, e, r in ens.short_text_names(text)]


def pii_finds(text: str) -> list[tuple[str, str, str]]:
    return [(c.detector, c.kind, text[c.start:c.end]) for c in det.detect_candidates(text, lang="en")
            if c.detector.startswith("pii")]


def pii_values(text: str) -> list[str]:
    return [v for _, _, v in pii_finds(text)]


# A long text of plain English: the name-pair rule of short texts does not answer for the rule under test.
PROSE = ("The parties met in the spring to discuss the supply of goods and the terms of payment for the year. "
         * 16)


# ------------------------------------------------------------------------- P04 "this is", "I am" and one word

@pytest.mark.parametrize("text", [
    "Hello, this is Zarvo. We ship on Monday.",
    "Hi all, I am Quillfern, the new tool of the team.",
    "Good news: I'm Dunvaara. More soon.",
    "Welcome. This is Thistlewood.",
])
def test_one_unknown_word_after_this_is_or_i_am_is_no_person(text):
    assert not [n for n in names(text) if n[0] == "short_self"], names(text)


@pytest.mark.parametrize("text,name", [
    ("Hello, this is Kaverion Thistlewood. We ship on Monday.", "Kaverion Thistlewood"),
    ("Hi all, I am Zarvenka Quillfeather, the new clerk.", "Zarvenka Quillfeather"),
    ("Hello, this is Oliver. We ship on Monday.", "Oliver"),
    ("Hi, I'm Margaret.", "Margaret"),
    ("Good morning, this is Dr Thistlewood.", "Thistlewood"),
    ("Hello, my name is Zarvenka.", "Zarvenka"),
    ("You can call me Zarvenka.", "Zarvenka"),
])
def test_two_words_a_first_name_or_a_title_after_this_is_or_i_am_is_a_person(text, name):
    assert ("short_self", name) in names(text), names(text)
    assert name not in masked(text)


# ---------------------------------------------------------------------------------- P25 dialogue lines

GLOSSARY = ("Scope: the work we do\nBudget: the money we spend\nZarvo: the tool we use\n"
            "Quillfern: the code name used\n")


def test_lines_of_a_glossary_with_different_head_words_are_no_dialogue():
    assert ens._dialogue(GLOSSARY) == (False, True)
    assert not [n for n in names(GLOSSARY + PROSE) if n[0] == "short_speaker"], names(GLOSSARY + PROSE)


def test_a_repeated_english_heading_is_no_speaker():
    text = "Note: the work we do\nNote: the money we spend\nZarvo: the tool we use\n"
    assert ens._dialogue(text) == (False, False)
    assert not [n for n in names(text + PROSE) if n[0] == "short_speaker"]


def test_a_speaker_that_repeats_makes_a_dialogue_and_each_speaker_is_masked():
    text = ("Zarvenka: the file is on the desk\nKaverion: the desk is locked now\n"
            "Zarvenka: the key is with the guard\n")
    assert ens._dialogue(text) == (True, True)
    found = [v for r, v in names(text + PROSE) if r == "short_speaker"]
    assert found == ["Zarvenka", "Kaverion", "Zarvenka"]
    out = masked(text + PROSE)
    assert "Zarvenka" not in out and "Kaverion" not in out


@pytest.mark.parametrize("text", [
    "Zarvenka: are you there now?\nKaverion: yes I am here\n",
    "Zarvenka: hello, the file is ready\nKaverion: thanks, send it to me\n",
    "Zarvenka: can we meet at noon?\nKaverion: sure, noon is fine!\n",
])
def test_two_lines_of_speech_with_two_speakers_are_masked(text):
    assert [v for r, v in names(text + PROSE) if r == "short_speaker"] == ["Zarvenka", "Kaverion"]
    out = masked(text + PROSE)
    assert "Zarvenka" not in out and "Kaverion" not in out


def test_one_line_of_speech_in_a_glossary_names_its_own_speaker_only():
    text = "Zarvo: the tool of the team\nKaverion: I will send you the file\n"
    assert [v for r, v in names(text + PROSE) if r == "short_speaker"] == ["Kaverion"]


def test_a_first_name_of_the_lexicon_before_a_colon_is_a_speaker_with_no_repeat():
    text = "Oliver: the file is on the desk\nMargaret: the desk is locked now\n"
    assert [v for r, v in names(text + PROSE) if r == "short_speaker"] == ["Oliver", "Margaret"]


# --------------------------------------------------------------------- P24 letters after a sign-off name

@pytest.mark.parametrize("text,name", [
    ("Speak soon.\n\nKind regards,\nZarvenka MBA\nDirector\n", "Zarvenka"),
    ("Speak soon.\n\nRegards,\nZarvenka (she/her)\n", "Zarvenka"),
    ("Speak soon.\n\nRegards,\nZarvenka M.B.A., FCA (Head of Sales)\n", "Zarvenka"),
    ("Speak soon.\n\nCheers, Zarvenka PhD\n", "Zarvenka"),
    ("Speak soon.\n\nYours sincerely,\nKaverion Thistlewood CEO\n", "Kaverion Thistlewood"),
    ("Speak soon.\n\nYours sincerely,\nKaverion Thistlewood (Head of Sales)\n", "Kaverion Thistlewood"),
])
def test_letters_or_a_bracket_after_the_name_of_a_sign_off(text, name):
    assert ("short_signoff", name) in names(text + PROSE), names(text + PROSE)
    out = masked(text + PROSE)
    for word in name.split():
        assert word not in out, out


@pytest.mark.parametrize("text", [
    "Speak soon.\n\nRegards,\nZarvenka LLP\n",
    "Speak soon.\n\nRegards,\nZarvenka will call you\n",
    "Speak soon.\n\nRegards,\nZarvenka and the team (all)\n",
    "Speak soon.\n\nRegards,\nZarvenka Holdings (UK)\n",
])
def test_a_company_or_a_sentence_after_a_sign_off_is_no_name(text):
    assert not [n for n in names(text + PROSE) if n[0] == "short_signoff"], names(text + PROSE)


def test_after_letters_ends_at_the_name_when_nothing_follows():
    text = "Zarvenka\nDirector"
    assert ens._after_letters(text, 8) == 8
    text = "Zarvenka MBA, FCA (she/her)\n"
    assert text[ens._after_letters(text, 8):] == "\n"


# --------------------------------------------------------------------------- P26 company local parts

@pytest.mark.parametrize("local", ["quillfern.group", "dunvale-holdings", "quillfernltd", "thistlewood.llc",
                                   "dunvaara_consulting", "quillfernholdings"])
def test_a_local_part_with_a_company_word_is_no_personal_mailbox(local):
    assert ens._shared_local(local) is True
    word = re.split(r"[._\-]", local)[0][:9].capitalize()
    text = "Write to " + local + "@mail.example or ask " + word + " for the form. " + PROSE
    assert not [n for n in names(text) if n[0] == "short_email_name"], names(text)


@pytest.mark.parametrize("local,word", [
    ("zarvenka.quillfeather", "Zarvenka"),
    ("z.quillfeather", "Quillfeather"),
    ("zarvenkaquill", "Zarvenka"),
    ("kaverion_t", "Kaverion"),
])
def test_a_personal_local_part_still_names_the_person(local, word):
    assert ens._shared_local(local) is False
    text = "Write to " + local + "@mail.example or ask " + word + " for the form. " + PROSE
    assert ("short_email_name", word) in names(text), names(text)
    assert word not in masked(text)


def test_two_words_of_one_local_part_are_one_name():
    text = "Write to zarvenka.quillfeather@mail.example; Zarvenka Quillfeather has the form. " + PROSE
    assert ("short_email_name", "Zarvenka Quillfeather") in names(text)


def test_many_addresses_cost_no_more_than_one_look_up_per_word():
    # 400 addresses and 20,000 capital words: the old rule tried every address at every word
    mails = " ".join("zarv%03dquill%03d@mail.example" % (i, i) for i in range(400))
    words = " ".join("Quill%s" % "".join(chr(97 + (i // 26 ** k) % 26) for k in range(3)) for i in range(20000))
    text = mails + " " + words
    t0 = time.perf_counter()
    list(ens._spans(text))
    assert time.perf_counter() - t0 < 5.0


# ------------------------------------------------------------------- P06 and P27 amounts and currency codes

@pytest.mark.parametrize("text", [
    "The fund paid USD 482 211 093 017 to the bank.",
    "The fund paid $ 482 211 093 017 to the bank.",
    "The debt reached 482 211 093 017 euros last year.",
    "The debt reached 12 482 211 093 017 dollars last year.",
    "The debt reached 482.211.093.017 euros last year.",
])
def test_an_amount_of_12_digits_or_more_in_groups_of_three_is_no_identifier(text):
    assert not pii_finds(text), pii_finds(text)
    assert masked(text) == text


@pytest.mark.parametrize("text,value", [
    ("Her card 4000000000000002 EUR 50 was charged.", "4000000000000002"),
    ("Her card 4000 0000 0000 0002 was charged 50 EUR.", "4000 0000 0000 0002"),
    ("Account 482211093017 USD 50 was paid.", "482211093017"),
    ("Call 482211093017 now.", "482211093017"),
    ("Call 482 211 093 017 dollars are not needed.", "482 211 093 017"),
    ("The fund paid USD 482211093017 to the bank.", "482211093017"),
    ("Her card 482 211 093 017 EUR 50 was charged.", "482 211 093 017"),
    ("Account 482 211 093 017 USD 50 was paid.", "482 211 093 017"),
    ("The number 4000 0000 0000 0002 USD is on file.", "4000 0000 0000 0002"),
    ("Dial +44 7700 900123 dollars are not needed.", "+44 7700 900123"),
])
def test_a_long_number_that_is_no_amount_is_still_masked(text, value):
    assert value in pii_values(text), pii_finds(text)
    assert value not in masked(text)


@pytest.mark.parametrize("code", ["FRF", "DEM", "ITL", "TRL", "PLN", "CZK", "HUF", "SEK", "RUB", "TRY", "UAH",
                                  "BGN", "RON", "ESP", "GRD", "ATS", "NOK", "DKK", "ISK", "ILS"])
def test_a_currency_code_next_to_a_number_in_groups_of_three_is_an_amount(code):
    for text in ("The award was " + code + " 12 500 000 000 in all.",
                 "The award was 12 500 000 000 " + code + " in all.",
                 "The award was " + code + " 12.500.000.000 in all."):
        assert not pii_finds(text), (text, pii_finds(text))


def test_the_currency_list_holds_codes_only():
    assert all(re.fullmatch(r"[A-Z]{3}", c) for c in pii._ISO_4217)
    assert len(pii._ISO_4217) >= 180


@pytest.mark.parametrize("text,value", [
    ("PLEASE TRY 07700 900123 AFTER NINE.", "07700 900123"),
    ("Please TRY 07700 900123 after nine.", "07700 900123"),
    ("File SVC 482211093 is open.", "482211093"),
    ("FILE OF DEM 482 211 093 IS OPEN.", "482 211 093"),
    ("Record SIT 4822 1109 3017 is open.", "4822 1109 3017"),
    ("Ref TOP-482211093 is open.", "482211093"),
])
def test_three_capitals_before_a_number_that_is_no_amount_keep_it_masked(text, value):
    assert value in pii_values(text), pii_finds(text)
    assert value not in masked(text)


# ------------------------------------------------------------------------- P11 "licence" and "PIN code"

@pytest.mark.parametrize("text", [
    "The software licence A1B2C lets ten users work.",
    "Each licence X9 covers one site.",
    "We hold licence B7K2M for the map data.",
])
def test_licence_alone_before_a_weak_value_is_no_identity_cue(text):
    assert not pii_finds(text), pii_finds(text)
    assert masked(text) == text


@pytest.mark.parametrize("text,value", [
    ("Licence: A1B2C", "A1B2C"),
    ("Her licence number A1B2C was shown.", "A1B2C"),
    ("Her licence no. A1B2C was shown.", "A1B2C"),
    ("My driving licence A1B2C was shown.", "A1B2C"),
    ("Her driver's license A1B2C was shown.", "A1B2C"),
    ("The licence QWERT.701015.J9.9AB was scanned.", "QWERT.701015.J9.9AB"),
    ("Her licence 51207733 was scanned.", "51207733"),
    ("The licence QWERTYUIOP was scanned.", "QWERTYUIOP"),
])
def test_licence_with_a_label_or_a_strong_value_is_an_identity_cue(text, value):
    assert value in pii_values(text), pii_finds(text)
    assert value not in masked(text)


@pytest.mark.parametrize("text,value", [
    ("My PIN code is 4417 and nobody knows it.", "4417"),
    ("PIN code: 44170", "44170"),
    ("Door pin-code 44170812 opens the gate.", "44170812"),
])
def test_the_number_after_pin_code_is_an_identifier_and_no_address(text, value):
    assert ("pii_pin_cue", "ID_CODE", value) in pii_finds(text), pii_finds(text)
    assert not [f for f in pii_finds(text) if f[1] == "ADDRESS"]
    assert value not in masked(text)


@pytest.mark.parametrize("text,value", [
    ("Pin code: 999999 (Quillnagar).", "999999"),
    ("Pin code 999 999, Quillnagar.", "999 999"),
    ("The postal code 99999 is right.", "99999"),
    ("Zip code: 99999", "99999"),
])
def test_a_post_code_after_its_label_is_still_an_address(text, value):
    assert ("pii_zip", "ADDRESS", value) in pii_finds(text), pii_finds(text)


# --------------------------------------------------------------------- P28 a number in brackets after a name

@pytest.mark.parametrize("text,value", [
    ("Mr Thistlewood (482211) signed the form.", "482211"),
    ("We met Kaverion Thistlewood (99999) at noon.", "99999"),
    ("Johnson (482211) signed the form.", "482211"),
    ("Then Margaret (48221) signed the form.", "48221"),
])
def test_a_number_in_brackets_after_a_person_is_an_identifier_and_no_address(text, value):
    assert ("pii_name_bracket_number", "ID_CODE", value) in pii_finds(text), pii_finds(text)
    assert not [f for f in pii_finds(text) if f[1] == "ADDRESS"]
    assert value not in masked(text)


@pytest.mark.parametrize("text,value", [
    ("We ship to Dunvaara (99999) each week.", "99999"),
    ("The office in Leeds (99999) is open.", "99999"),
    ("The depot of Greater Dunvaara (999999) is open.", "999999"),
])
def test_a_post_code_in_brackets_after_a_town_is_still_an_address(text, value):
    assert ("pii_town_bracket_pc", "ADDRESS", value) in pii_finds(text), pii_finds(text)
    assert value not in masked(text)


# ---------------------------------------------------------- P14 the dictionary module must be there

def test_a_missing_dictionary_module_fails_loud(monkeypatch):
    for mod in (ens, pii):
        assert not re.search(r"(?m)^\s*except ImportError", inspect.getsource(mod))
    import ragbase_shield.engine as engine_pkg

    assert ens._dict_word("table") is True  # the module is loaded and bound to the package
    monkeypatch.setitem(sys.modules, "ragbase_shield.engine.en_cross_guard", None)
    monkeypatch.delattr(engine_pkg, "en_cross_guard")
    with pytest.raises(ImportError):
        ens._dict_word("zzzunknownword")
    with pytest.raises(ImportError):
        pii._dictionary_word("zzzunknownword")


def test_the_dictionary_test_answers_when_the_module_is_there():
    assert ens._dict_word("table") is True and ens._dict_word("pet") is True
    assert ens._dict_word("zarvenka") is False
    assert pii._dictionary_word("table") is True and pii._dictionary_word("zarvenka") is False


# ------------------------------------------------- P15 helpers of other modules are bound at one place

@pytest.mark.parametrize("mod,max_lines", [(pii, 1), (ens, 4)])
def test_internal_names_of_other_modules_are_read_at_one_place_only(mod, max_lines):
    """The owner modules have no public names yet (they belong to other groups). Until then each module of this
    group reads the internal names in one small block, through a getter that takes the public name first."""
    src = inspect.getsource(mod)
    lines = [ln for ln in src.splitlines()
             if re.search(r"\b(?:det|lc|cg|_det\(\))\._[A-Za-z]", ln) and not ln.lstrip().startswith(("#", '"'))
             and "``" not in ln]
    assert len(lines) <= max_lines, lines


def test_a_public_name_of_the_owner_module_is_taken_first(monkeypatch):
    marker = object()
    monkeypatch.setattr(det, "scan_at_stems", marker, raising=False)
    assert pii._shared("_scan_at_stems") is marker
    monkeypatch.delattr(det, "scan_at_stems")
    assert pii._shared("_scan_at_stems") is det._scan_at_stems


# ---------------------------------------------------------- P16 a dossier number added twice (vault.py)

def test_a_dossier_number_added_again_far_from_the_tail_is_listed_once(tmp_path):
    from ragbase_shield import vault as V

    with V.Registry(tmp_path / "home") as reg:
        for i in range(14):
            f = tmp_path / "clients" / f"matter-{i:03d}"
            f.mkdir(parents=True)
            (f / "note.txt").write_text(f"Invented note {i}.\n", encoding="utf-8")
            reg.add_dossier(f)
        first = [d.num for d in reg.open_all()]
        assert first == sorted(set(first)) and len(first) == 14
        ver = reg.list_version()
        reg._added.extend([first[0], first[2]])  # numbers of the list, far from its tail, reported again
        again = [d.num for d in reg.open_all()]
        assert again == first
        assert reg._list_nums == first
        assert reg.list_version() == ver
