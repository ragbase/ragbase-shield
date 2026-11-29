"""Round 3, precision step and review fixes M01 and M02 (English only).

Every name, firm, programme and number here is invented. Rules: ``engine/en_precision.py`` (a Title Case title of
ordinary words is no name; a gender word; "IDs"), ``service.Service._foreign_hit`` (the last check across dossiers).
"""
from __future__ import annotations

import pytest

from ragbase_shield import service
from ragbase_shield.engine import Masker, MemoryStore
from ragbase_shield.engine import en_precision as enprec


def _mask(text: str, locale: str = "en") -> str:
    return Masker(MemoryStore(locale=locale), locale=locale, use_ner=False).mask(text).text


def _at(text: str, value: str, kind: str, rule: str) -> bool:
    s = text.index(value)
    return enprec.rule_not_a_name(text, s, s + len(value), kind, rule)


# ------------------------------------------------------------------ 1. a Title Case title of ordinary words

@pytest.mark.parametrize("text,value", [
    ("Please join the Urban Garden Network Open Day next week.", "Urban Garden Network"),  # the title goes on
    ("We are pleased to present our Personal Brand Management service to you.", "Personal Brand Management"),
    ("Thank you for joining the Community Reading Group sessions in March.", "Community Reading Group"),
    ("This note covers the new Interest Rate Tools for the branch.", "Interest Rate Tools"),
])
def test_a_title_of_ordinary_words_is_no_company(text, value):
    assert _at(text, value, "ORG", "suffix")
    assert value in _mask(text)


@pytest.mark.parametrize("text,value", [
    ("We met Quarry Bend Engineering last week about the invoice.", "Quarry Bend Engineering"),  # no cue
    ("I enclose the Brakevald Capital Partners Annual Report for the year.", "Brakevald Capital Partners"),
    ("We act for our client Tregwynt Marine Insurance in this claim.", "Tregwynt Marine Insurance"),
    ("The lease of The Corn Exchange Offices ends in May.", "Corn Exchange"),  # a building: a site word follows
    ("Payment goes to Harbour Light Holdings Ltd Annual Fund.", "Harbour Light Holdings"),
    ("We instruct Moss & Fern Solutions Limited today.", "Moss & Fern Solutions"),
    ("Under the Belding Services Agreement the fees are fixed.", "Belding Services"),  # "beld" + "ing" is no word
    ("Under the Harbour Light Services Agreement the fees are fixed.", "Harbour Light Services"),  # document word
])
def test_a_company_keeps_its_reading(text, value):
    assert not _at(text, value, "ORG", "suffix")


def test_companies_with_a_distinctive_word_or_no_cue_are_still_masked():
    out = _mask("We met Quarry Bend Engineering last week about the invoice. I enclose the Brakevald Capital "
                "Partners Annual Report for the year.")
    assert "Quarry Bend" not in out and "Brakevald" not in out


@pytest.mark.parametrize("text,value,gone", [
    ("She leads the Bird Song Identification project in the valley.", "Song Identification", True),
    ("Subject: Spring Walk Trails Feedback", "Spring Walk Trails", True),
    ("I wrote to Sierra Meridian today about the lease.", "Sierra Meridian", False),  # a person: no cue
    ("I wrote to Spring Walker Annual about it.", "Spring Walker", False),  # a surname-like word: not ordinary
])
def test_a_title_that_starts_with_a_first_name_word(text, value, gone):
    assert _at(text, value, "PERSON", "first_name") is gone


def test_persons_are_still_masked():
    out = _mask("I wrote to Sierra Meridian today about the lease. Dear Ms Orsolwen Treloar, thank you.")
    assert "Meridian" not in out and "Treloar" not in out


def test_label_plural_and_gender_words():
    assert enprec.rule_not_a_name("the employee IDs such as", 13, 16, "PERSON", "apposition")
    assert enprec.model_not_a_name("Gender: Non-binary", 8, 18, "PERSON")
    assert enprec.model_not_a_name("identifies as Genderfluid and", 14, 25, "ORG")
    assert enprec.rule_not_a_name("recorded as Agender and Female in", 12, 30, "ORG", "suffix")
    assert not enprec.model_not_a_name("Dear Malena Ford,", 5, 16, "PERSON")
    assert not enprec.rule_not_a_name("Dear Mr Male,", 8, 12, "PERSON", "title")  # a person after a title stays


def test_french_text_never_reaches_the_precision_rules(monkeypatch):
    text = ("Madame Orsolwen Treloar a rejoint le programme Urban Garden Network Open Day de la société Brakevald "
            "Conseil SAS, 12 rue des Lilas, 75011 Paris, le 3 mars 2026.")
    before = _mask(text, "fr")

    def boom(*a, **k):
        raise AssertionError("English precision rule called on French text")

    monkeypatch.setattr(enprec, "rule_not_a_name", boom)
    monkeypatch.setattr(enprec, "model_not_a_name", boom)
    assert _mask(text, "fr") == before


# ------------------------------------------------------------------ 2. the last check across dossiers

@pytest.fixture
def svc_en(tmp_path, monkeypatch):
    monkeypatch.delenv("RAGBASE_SHIELD_MULTI_DOSSIER", raising=False)
    monkeypatch.delenv("RAGBASE_SHIELD_DOSSIER", raising=False)
    monkeypatch.delenv("RAGBASE_SHIELD_LANGUAGE", raising=False)
    monkeypatch.setenv("RAGBASE_SHIELD_LOCALE", "en")
    service.reset()

    def dossier(name: str, people=(), orgs=(), model_orgs=()) -> str:
        folder = tmp_path / name
        folder.mkdir()
        (folder / "note.txt").write_text("File note.\n", encoding="utf-8")
        code = service.add_dossier(folder)["code"]
        for p in people:
            service.register(code, "PERSON", p)
        for o in orgs:
            service.register(code, "ORG", o)
        d = service.default()._dossier(code)
        for o in model_orgs:
            d.add("ORG", o, service._safe_norm("ORG", o), source="ner")
        return code

    yield dossier
    service.reset()


def test_m02_a_surname_like_word_and_a_place_of_another_dossier_are_still_replaced(svc_en):
    # parts of client names of the first matter, written with a capital in a text of the second matter
    svc_en("first", people=["Orsolwen Baker", "Jocelyn Marsh"], orgs=["Chester Quarrington Holdings",
                                                                    "Stone Tregwynt Partners"])
    mine = svc_en("second", people=["Ysolde Okonedo"])
    svc = service.default()
    text = ("We wrote to Baker about the timetable for the hearing, and Ms Marsh called about the disclosure of "
            "the documents. The Chester account and the Stone account are both closed since the hearing.")
    out = svc.guard_output(text, mine)
    assert "Baker" not in out and "Marsh" not in out and "Chester" not in out and "Stone" not in out
    assert service.restore_text(out, mine) == text


def test_m02_days_months_and_function_words_stay(svc_en):
    svc_en("first", people=["Thursday's Brigham", "April Quillfeather"])
    mine = svc_en("second", people=["Ysolde Okonedo"])
    svc = service.default()
    text = ("The hearing is listed for Thursday and the bundle is due in April, as agreed with the tribunal and "
            "with the other side before the completion of the inquiry.")
    assert svc.guard_output(text, mine) == text


def test_m01_a_client_name_in_small_letters_of_another_dossier_is_still_replaced(svc_en):
    # a company of ordinary words that the rules or the user registered in the FIRST matter
    svc_en("first", orgs=["Harbour Light Limited", "Human Rights Building, Strasbourg"])
    mine = svc_en("second", people=["Ysolde Okonedo"])
    svc = service.default()
    text = ("We spoke to harbour light about the lease, and they agreed to the completion date and to the costs of "
            "the inquiry before the tribunal, with respect for human rights as the court asked.")
    out = svc.guard_output(text, mine)
    assert "harbour light" not in out and "human rights" not in out
    assert service.restore_text(out, mine) == text


def test_m01_a_model_only_phrase_of_another_dossier_stays_in_small_letters(svc_en):
    svc_en("first", model_orgs=["Widowed Mother's Allowance", "Human Rights Building"])
    mine = svc_en("second", people=["Ysolde Okonedo"])
    svc = service.default()
    text = ("The applicant claimed a widowed mother's allowance and relied on respect for human rights before the "
            "tribunal, which gave its decision on the completion of the inquiry.")
    assert svc.guard_output(text, mine) == text


def test_an_ordinary_word_of_a_plain_word_value_stays_in_a_title_of_another_dossier(svc_en):
    # "Personal Brand Management", "Required Training Group", "Song Identification": misread titles of the first matter, all
    # ordinary words. In the labels and headings of the second matter their words are the words of the text
    svc_en("first", people=["Song Identification"], orgs=["Personal Brand Management", "Required Training Group"])
    mine = svc_en("second", people=["Ysolde Okonedo"])
    svc = service.default()
    text = ("Client intake form of the firm for the new matter.\n1. Personal Information of the client and the "
            "address for service.\n2. National Identification Number or Tax Identification Number of the client.\n"
            "3. Documents Required by the client: a copy of the lease and of the notice.\n")
    assert svc.guard_output(text, mine) == text
    assert not {"personal", "identification", "required"} & {e["value"].lower() for e in service.entities(mine)}
    # the whole value is still replaced
    out = svc.guard_output("We reviewed the Personal Brand Management file before the hearing of the claim.", mine)
    assert "Personal Brand Management" not in out


def test_an_ordinary_word_of_a_client_name_of_another_dossier_is_still_replaced(svc_en):
    # "Firth" is a dictionary word and "Firth Mercantile Limited" is a client of the first matter: mid-sentence
    # the capital says "name". "Personal Brakevald Advisers" holds a distinctive word: replaced also in a title
    svc_en("first", orgs=["Firth Mercantile Limited", "Personal Brakevald Advisers"])
    mine = svc_en("second", people=["Ysolde Okonedo"])
    svc = service.default()
    text = ("We reviewed the Firth account before the hearing of the claim, and the form of the matter was sent to "
            "the tribunal with the bundle.\n1. Personal Information of the client.\n")
    out = svc.guard_output(text, mine)
    assert "Firth" not in out and "Personal" not in out


def test_m02_a_common_word_of_the_lists_that_is_no_name_word_stays(svc_en):
    # "Global" and "Account" of names of the first matter: words of the English lists, no first name, no
    # surname-like word, no place. The whole name is replaced
    svc_en("first", orgs=["Global Tregwynt Partners", "Account Quillfeather Advisers"])
    mine = svc_en("second", people=["Ysolde Okonedo"])
    svc = service.default()
    text = ("We spoke to the Global team about the lease, and the Account manager agreed to the completion date "
            "and to the costs of the inquiry before the tribunal.")
    assert svc.guard_output(text, mine) == text
    out = svc.guard_output("We wrote to Global Tregwynt Partners about the timetable for the hearing of the claim.",
                           mine)
    assert "Tregwynt" not in out and "Global" not in out

