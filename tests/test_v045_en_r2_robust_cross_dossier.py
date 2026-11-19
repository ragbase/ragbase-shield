"""0.4.5 round 2, group "robust", B3: the cross-dossier check of the service never spreads a lower-case English word.

A one-word value that another dossier registered as a name ("Base", from "Base salary" read as a person) was
replaced in every later dossier even where the text writes it as the ordinary word ("touch base"), then minted
there as a new entity, so it spread from dossier to dossier. Rule (a general property of English): English writes
a name with a capital, so a one-word value of another dossier written all in lower case in English prose (not
chat-like) is the ordinary word. Chat-like English and French text keep the 0.4.4 rule. Every name is invented."""
from __future__ import annotations

from pathlib import Path

import pytest

from ragbase_shield import service


@pytest.fixture(autouse=True)
def _fresh(monkeypatch):
    monkeypatch.delenv("RAGBASE_SHIELD_MULTI_DOSSIER", raising=False)
    monkeypatch.delenv("RAGBASE_SHIELD_DOSSIER", raising=False)
    monkeypatch.delenv("RAGBASE_SHIELD_LANGUAGE", raising=False)
    service.reset()
    yield
    service.reset()


def _dossier(tmp_path: Path, name: str, text: str, people=(), orgs=()) -> str:
    folder = tmp_path / name
    folder.mkdir()
    (folder / "note.txt").write_text(text, encoding="utf-8")
    code = service.add_dossier(folder)["code"]
    for p in people:
        service.register(code, "PERSON", p)
    for o in orgs:
        service.register(code, "ORG", o)
    return code


def _values(code: str) -> set[str]:
    return {e["value"].lower() for e in service.entities(code)}


@pytest.fixture
def en(tmp_path, monkeypatch):
    monkeypatch.setenv("RAGBASE_SHIELD_LOCALE", "en")
    service.reset()
    other = _dossier(tmp_path, "first", "Engagement letter.\n", people=["Base", "Quarrington", "Loop"],
                     orgs=["Premium"])
    mine = _dossier(tmp_path, "second", "File note.\n", people=["Tamsin Okonedo"])
    third = _dossier(tmp_path, "third", "Attendance note.\n", people=["Hollis Varga"])
    return {"other": other, "mine": mine, "third": third}


ENGLISH_PROSE = [
    "I wanted to touch base about the renewal before Friday.",
    "The base salary is fixed and the premium is paid each quarter.",
    "Please keep the finance team in the loop on the escrow.",
    "We will loop back once the buyer confirms the completion date.",
    "Our client asked whether the premium can be paid in two parts.",
]


@pytest.mark.parametrize("text", ENGLISH_PROSE)
def test_lower_case_word_of_another_dossier_stays_in_english_prose(en, text):
    assert service.default().guard_output(text, en["mine"]) == text


def test_no_word_of_another_dossier_is_minted_or_spread(en):
    svc = service.default()
    for text in ENGLISH_PROSE:
        svc.guard_output(text, en["mine"])
    assert not {"base", "loop", "premium"} & _values(en["mine"])
    assert svc.guard_output(ENGLISH_PROSE[0], en["third"]) == ENGLISH_PROSE[0]
    assert not {"base", "loop", "premium"} & _values(en["third"])


def test_capitalised_name_of_another_dossier_is_still_replaced_in_english(en):
    out = service.default().guard_output("Our call with Quarrington went well.", en["mine"])
    assert "Quarrington" not in out
    assert service.restore_text(out, en["mine"]) == "Our call with Quarrington went well."


def test_lower_case_name_of_another_dossier_is_still_replaced_in_chat_like_english(en):
    text = "hey\nspoke to quarrington today\nall good"
    out = service.default().guard_output(text, en["mine"])
    assert "quarrington" not in out


def test_the_check_also_holds_for_the_cheap_has_registered_test(en):
    svc = service.default()
    assert not svc._has_registered(ENGLISH_PROSE[0], svc.registry.get(en["mine"]))
    assert svc._has_registered("Our call with Quarrington went well.", svc.registry.get(en["mine"]))


def test_own_one_word_value_stays_in_lower_case_english_prose(tmp_path, monkeypatch):
    # a dossier that holds a one-word value by mistake ("Ledger" from "Ledger review" read as a name): its own
    # canary no longer replaces the ordinary lower-case word in its English prose, so the mistake does not grow
    monkeypatch.setenv("RAGBASE_SHIELD_LOCALE", "en")
    service.reset()
    mine = _dossier(tmp_path, "solo", "File note.\n", people=["Ledger", "Quarrington"])
    svc = service.default()
    text = "Please post the ledger entries before the quarter closes."
    assert svc.guard_output(text, mine) == text
    assert "Quarrington" not in svc.guard_output("Quarrington called about the ledger.", mine)
    assert "quarrington" not in svc.guard_output("ok\nquarrington called\nthx", mine)


def test_own_lower_case_part_of_a_longer_name_is_still_replaced(tmp_path, monkeypatch):
    # an informal e-mail inside a formal file: "told nkemdi" is the client's own person "Nkemdi Arrowsmith"
    monkeypatch.setenv("RAGBASE_SHIELD_LOCALE", "en")
    service.reset()
    mine = _dossier(tmp_path, "solo2", "File note.\n", people=["Nkemdi Arrowsmith"], orgs=["Vellacott Data Ltd"])
    svc = service.default()
    text = ("Dear Ms Pryce,\nThank you for your letter of 3 May.\nI also told nkemdi about the vellacott files.\n"
            "Yours sincerely,\nA. Pryce\n")
    out = svc.guard_output(text, mine)
    assert "nkemdi" not in out and "vellacott" not in out


# ------------------------------------------------------------------------------------------- French: unchanged

@pytest.fixture
def fr(tmp_path, monkeypatch):
    monkeypatch.setenv("RAGBASE_SHIELD_LOCALE", "fr")
    service.reset()
    other = _dossier(tmp_path, "autre", "Acte de cession.\n", people=["Brakevald", "Base"])
    mine = _dossier(tmp_path, "client", "Compte rendu.\n", people=["Isaure Wardec"])
    return {"other": other, "mine": mine}


@pytest.mark.parametrize("text", [
    "J'ai parlé à brakevald hier au téléphone, il confirme la cession.",
    "Le courrier de brakevald est arrivé ce matin au cabinet.",
    "Selon brakevald, la date de signature est maintenue.",
])
def test_french_lower_case_surname_of_another_dossier_is_still_caught(fr, text):
    out = service.default().guard_output(text, fr["mine"])
    assert "brakevald" not in out.lower()
    assert service.restore_text(out, fr["mine"]) == text


def test_french_text_keeps_the_044_rule_for_a_one_word_value(fr):
    # 0.4.4 behaviour, kept byte for byte in French: a whole one-word value of another dossier is replaced in
    # any case
    out = service.default().guard_output("La base de calcul est fixée par le contrat.", fr["mine"])
    assert "base de calcul" not in out


def test_english_dossier_language_setting_fr_keeps_the_044_rule(en, monkeypatch):
    monkeypatch.setenv("RAGBASE_SHIELD_LANGUAGE", "fr")
    out = service.default().guard_output(ENGLISH_PROSE[0], en["mine"])
    assert "touch base" not in out
