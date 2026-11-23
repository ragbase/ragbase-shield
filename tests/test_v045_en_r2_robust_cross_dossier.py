"""0.4.5 round 2, group "robust", B3: the cross-dossier canary of the service never spreads an ordinary English word.

A one-word value that a dossier registered as a name by mistake ("Base", from "Base salary") was replaced in every
later dossier even where the text writes the ordinary word ("touch base"), then made a name there too, so it
spread from dossier to dossier. Rule (a general property of English): English writes a proper name with a capital.
So a one-word value written all in lower case that is an ORDINARY ENGLISH WORD (Webster's Second International,
minus first names and frequent surnames) stays as it is in English prose. A lower-case word that is no ordinary word
("quarrington") is a name written informally: still replaced, in another dossier and in the own dossier. French
text, short text without English cue and chat-like text keep the 0.4.4 rule. Every name here is invented."""
from __future__ import annotations

import time
from pathlib import Path

import pytest

from ragbase_shield import service
from ragbase_shield.engine import en_cross_guard as cg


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
    other = _dossier(tmp_path, "first", "Engagement letter.\n",
                     people=["Base", "Quarrington", "Loop", "Pellingham", "Ledger"], orgs=["Premium"])
    mine = _dossier(tmp_path, "second", "File note.\n", people=["Ysolde Okonedo"])
    third = _dossier(tmp_path, "third", "Attendance note.\n", people=["Wynstan Varga"])
    return {"other": other, "mine": mine, "third": third}


ENGLISH_PROSE = [
    "I wanted to touch base with you about the renewal of the lease before Friday afternoon.",
    "The base salary is fixed by the contract and the premium is paid at the end of each quarter.",
    "Please keep the finance team in the loop on the escrow and on the completion statement as well.",
    "We will loop back to you once the buyer confirms the completion date and the amount of the deposit.",
    "Our client asked whether the premium can be paid in two parts, and whether the insurer will agree to that.",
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
    text = "Our call with Quarrington went well and the parties agreed the timetable for the disclosure."
    out = service.default().guard_output(text, en["mine"])
    assert "Quarrington" not in out
    assert service.restore_text(out, en["mine"]) == text


# D1: a real surname of another dossier written in lower case in formal English prose is still caught
@pytest.mark.parametrize("text", [
    "I spoke to quarrington yesterday and he agreed to the revised timetable for the hearing.",
    "Thank you for the update. Please send the signed draft to pellingham before Friday at noon.",
    "Note of the call: quarrington confirmed that the deposit was received on 3 April by the agent.",
])
def test_lower_case_surname_of_another_dossier_is_still_replaced_in_formal_english(en, text):
    out = service.default().guard_output(text, en["mine"])
    assert "quarrington" not in out and "pellingham" not in out
    assert service.restore_text(out, en["mine"]) == text


def test_lower_case_name_of_another_dossier_is_still_replaced_in_chat_like_english(en):
    text = "hey\nspoke to quarrington today\nall good"
    out = service.default().guard_output(text, en["mine"])
    assert "quarrington" not in out


def test_the_check_also_holds_for_the_cheap_has_registered_test(en):
    svc = service.default()
    assert not svc._has_registered(ENGLISH_PROSE[0], svc.registry.get(en["mine"]))
    assert svc._has_registered("Our call with Quarrington went well and the parties agreed the timetable.",
                               svc.registry.get(en["mine"]))
    assert svc._has_registered("I spoke to quarrington yesterday and he agreed to the revised timetable.",
                               svc.registry.get(en["mine"]))


# D2: the own dossier
def test_own_one_word_ordinary_word_stays_in_lower_case_english_prose(tmp_path, monkeypatch):
    # a dossier that holds a one-word value by mistake ("Ledger" from "Ledger review" read as a name): its own
    # canary no longer replaces the ordinary lower-case word in its English prose, so the mistake does not grow
    monkeypatch.setenv("RAGBASE_SHIELD_LOCALE", "en")
    service.reset()
    mine = _dossier(tmp_path, "solo", "File note.\n", people=["Ledger", "Quarrington"])
    svc = service.default()
    text = "Please post the ledger entries before the quarter closes and send the summary to the auditors."
    assert svc.guard_output(text, mine) == text
    assert "Quarrington" not in svc.guard_output("Quarrington called about the ledger and the audit.", mine)
    assert "quarrington" not in svc.guard_output("ok\nquarrington called\nthx", mine)


@pytest.mark.parametrize("text", [
    "Dear Sir,\nWe act for Mr Quarrington. Our client quarrington instructs us to reply to your letter.\n"
    "Yours faithfully,",
    "Meeting note: ysolde will attend the mediation in Leeds on 2 June with the other members of the team.",
    "Following the call, pellingham asked for the signed lease by Monday and for a copy of the plan.",
])
def test_own_one_word_name_in_lower_case_is_still_replaced(tmp_path, monkeypatch, text):
    monkeypatch.setenv("RAGBASE_SHIELD_LOCALE", "en")
    service.reset()
    mine = _dossier(tmp_path, "own", "File note.\n", people=["Quarrington", "Ysolde", "Pellingham"])
    out = service.default().guard_output(text, mine)
    assert not {"quarrington", "ysolde", "pellingham"} & set(out.lower().replace(".", " ").replace(",", " ").split())


def test_own_lower_case_part_of_a_longer_name_is_still_replaced(tmp_path, monkeypatch):
    monkeypatch.setenv("RAGBASE_SHIELD_LOCALE", "en")
    service.reset()
    mine = _dossier(tmp_path, "solo2", "File note.\n", people=["Nkemdi Arrowsmith"], orgs=["Kettlewick Data Ltd"])
    svc = service.default()
    text = ("Dear Ms Tregear,\nThank you for your letter of 3 May.\nI also told nkemdi about the kettlewick files.\n"
            "Yours sincerely,\nA. Tregear\n")
    out = svc.guard_output(text, mine)
    assert "nkemdi" not in out and "kettlewick" not in out


# D4: a hard-wrapped formal letter is prose, not chat
def test_hard_wrapped_formal_letter_keeps_the_ordinary_word(en):
    text = ("Dear Ms Corrigan,\n\nThank you for your letter of 4 May. We have now reviewed the draft and\n"
            "we agree that the premium for 2025 should be paid in two parts, subject to\n"
            "the usual conditions. The base amount due in June is not affected and\n"
            "remains payable on the date set out in clause 6.\n\nYours sincerely,\nP. Marrowby")
    svc = service.default()
    assert svc.guard_output(text, en["mine"]) == text
    assert not {"premium", "base"} & _values(en["mine"])


def test_subject_line_and_lower_case_list_items_are_not_chat(en):
    text = ("re: premium and related matters (draft 3)\n\n- base terms confirmed by the board\n"
            "- signing pack circulated to all the parties on Monday")
    assert service.default().guard_output(text, en["mine"]) == text


def test_prose_chat_reads_only_sentence_starts():
    assert not cg.prose_chat("We have reviewed the draft and\nthe usual terms apply.\n\nKind regards,\nA.")
    assert cg.prose_chat("hey\nspoke to them today\nall good")
    assert cg.prose_chat("ok.\nsure.\nlet me check.\nthanks.")
    assert cg.prose_chat("<@U123> can you look at this")


# D5: a capitalised ordinary word at a place where English capitalises any word is never minted
@pytest.mark.parametrize("text", [
    "Premium payments are made on the last business day of each month under the policy.",
    "LEDGER\n\n1. The Company shall keep the accounts set out below in the usual form.",
    "Ledger Schedule\n\nThe amounts below are indicative only and are not part of the offer.",
])
def test_capitalised_ordinary_word_at_a_capital_place_is_not_minted(en, text):
    svc = service.default()
    svc.guard_output(text, en["mine"])
    assert not {"premium", "ledger"} & _values(en["mine"])


def test_capitalised_word_mid_sentence_is_still_minted_and_restorable(en):
    text = "We met Quarrington and the broker at the offices of the insurer in Leeds on Monday."
    out = service.default().guard_output(text, en["mine"])
    assert "quarrington" in _values(en["mine"])
    assert service.restore_text(out, en["mine"]) == text


# D6: the English judgement is read once per canary call, so the guard stays linear
def test_english_judgement_runs_once_per_guard_call(en, monkeypatch):
    calls = []
    real = cg.english_text

    def counted(*a, **k):
        calls.append(1)
        return real(*a, **k)

    monkeypatch.setattr(cg, "english_text", counted)
    unit = "The base fee and the premium fall due; the ledger is kept by the buyer under clause 4. "
    text = unit * 300
    assert service.default().guard_output(text, en["mine"]) == text
    assert len(calls) == 1
    calls.clear()
    service.default()._has_registered(text, service.default().registry.get(en["mine"]))
    assert len(calls) <= 1


def test_guard_time_grows_linearly_with_many_hits(en):
    svc = service.default()
    unit = "The base fee and the premium fall due; the ledger is kept by the buyer under clause 4. "
    small = unit * (100_000 // len(unit))
    big = unit * (400_000 // len(unit))  # about 13,000 hits
    svc.guard_output(small[:2000], en["mine"])
    t0 = time.process_time()
    svc.guard_output(small, en["mine"])
    t_small = time.process_time() - t0
    t0 = time.process_time()
    assert svc.guard_output(big, en["mine"]) == big
    t_big = time.process_time() - t0
    # linear: about 4 times; the quadratic version of the first draft was about 10 times (26.96 s / 2.60 s)
    assert t_big < 7 * max(t_small, 0.05)


# ------------------------------------------------------------------------------------------- French: unchanged

@pytest.fixture
def fr(tmp_path, monkeypatch):
    monkeypatch.setenv("RAGBASE_SHIELD_LOCALE", "fr")
    service.reset()
    other = _dossier(tmp_path, "autre", "Acte de cession.\n", people=["Brakevald", "Base", "Prime"])
    mine = _dossier(tmp_path, "client", "Compte rendu.\n", people=["Isaure Wardec"])
    return {"other": other, "mine": mine}


FRENCH = [
    "J'ai parlé à brakevald hier au téléphone, il confirme la cession.",
    "Le courrier de brakevald est arrivé ce matin au cabinet.",
    "Selon brakevald, la date de signature est maintenue.",
]


@pytest.mark.parametrize("text", FRENCH)
def test_french_lower_case_surname_of_another_dossier_is_still_caught(fr, text):
    out = service.default().guard_output(text, fr["mine"])
    assert "brakevald" not in out.lower()
    assert service.restore_text(out, fr["mine"]) == text


def test_french_text_keeps_the_044_rule_for_a_one_word_value(fr):
    # 0.4.4 behaviour, kept byte for byte in French: a whole one-word value of another dossier is replaced in
    # any case
    out = service.default().guard_output("La base de calcul est fixée par le contrat de travail du salarié.",
                                         fr["mine"])
    assert "base de calcul" not in out


# D3: French text in a dossier whose language setting is "en", or whose locale is English, keeps the 0.4.4 rule
@pytest.mark.parametrize("text", FRENCH + [
    "La base de calcul de la prime est fixée par le contrat de travail du salarié depuis 2021.",
    "- prime : 2 000 EUR",
    "Objet : base salariale et prime 2025",
])
@pytest.mark.parametrize("setting", ["en", "auto"])
def test_french_text_in_an_english_dossier_keeps_the_044_rule(tmp_path, monkeypatch, text, setting):
    monkeypatch.setenv("RAGBASE_SHIELD_LOCALE", "en")
    monkeypatch.setenv("RAGBASE_SHIELD_LANGUAGE", setting)
    service.reset()
    _dossier(tmp_path, "autre", "Note.\n", people=["Brakevald", "Base", "Prime"])
    mine = _dossier(tmp_path, "client", "Note.\n", people=["Isaure Wardec"])
    out = service.default().guard_output(text, mine)
    low = out.lower()
    for word in ("brakevald", "base", "prime"):
        assert f" {word} " not in f" {low} ".replace(",", " ").replace(":", " ")
    assert service.restore_text(out, mine) == text


def test_english_dossier_language_setting_fr_keeps_the_044_rule(en, monkeypatch):
    monkeypatch.setenv("RAGBASE_SHIELD_LANGUAGE", "fr")
    out = service.default().guard_output(ENGLISH_PROSE[0], en["mine"])
    assert "touch base" not in out


def test_english_text_judgement_on_french_and_short_texts():
    assert not cg.english_text("Selon la note du cabinet, la base de calcul est fixée par le contrat signé hier.")
    assert not cg.english_text("Objet : base salariale et prime 2025", "en", True)
    assert not cg.english_text("- prime : 2 000 EUR", "en", True)
    assert not cg.english_text("re: premium and related matters (draft 3)", "auto", False)  # French locale
    assert cg.english_text("re: premium and related matters (draft 3)", "auto", True)
    assert not cg.english_text(ENGLISH_PROSE[0], "fr", True)
