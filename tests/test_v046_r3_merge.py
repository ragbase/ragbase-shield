"""Round 3 merge (lanes robust, legal, pii, ner): the interactions of the merged English engine.

Every name, firm, street and number here is invented (ZZ postcodes, 99999 ZIP codes, .example and .test domains,
numbers in the 99 ranges). Rules: ``engine/en_legal_prose.py`` (rule 9, private bodies named after their kind),
``engine/masker.py`` (the order of the rule names, the name pairs and the model merge).
"""
from __future__ import annotations

import pytest

from ragbase_shield import service
from ragbase_shield.engine import Masker, MemoryStore
from ragbase_shield.engine import en_cross_guard as cg
from ragbase_shield.engine import en_legal_prose as enlp
from ragbase_shield.engine import merge as mg


def _mask(*texts: str):
    m = Masker(MemoryStore(locale="en"), locale="en", use_ner=False)
    res = None
    for t in texts:
        res = m.mask(t)
    last = texts[-1]
    return res.text, [(s.kind, last[s.start:s.end]) for s in res.spans]


def _named_bodies(text: str) -> list[str]:
    return [text[s:e] for s, e, k, r in enlp.rule_spans(text) if r == "named_body"]


# ------------------------------------------------------------------ 1. a party named by its role is no body name

def test_a_role_defined_after_a_company_word_stays_readable():
    text = ("PROMISSORY NOTE\nFOR VALUE RECEIVED, the undersigned promises to pay to Quillmere Canvas, LLC, a "
            "Florida limited liability company (\"Holder\"), at 12 Example Road, Osterby, FL 99999, or at such other "
            "place as Holder may designate, the principal sum. If any installment is not paid within ten (10) days "
            "after it is due, Holder may declare the entire unpaid balance due.\n")
    assert "Holder" not in _named_bodies(text)
    out, spans = _mask(text)
    assert out.count("Holder") == 3, out
    assert "Quillmere Canvas" not in out


def test_the_respondent_of_a_claim_form_stays_readable():
    text = ("2 Respondent's details\n2.1 Name of employer: Brackwell Data Systems DAC\n2.5 Second respondent: Orla "
            "Fenwick, c/o the First Respondent\nGROUNDS OF COMPLAINT\n1. The Claimant worked for the Respondent, an "
            "Irish designated activity company (CRO no. 999999). The Respondent dismissed her on 9 July 2026, and "
            "the Second Respondent wrote to her.\n")
    assert not [v for v in _named_bodies(text) if "Respondent" in v]
    out, spans = _mask(text)
    assert out.count("Respondent") == 5, out
    assert "Orla Fenwick" not in out and "Brackwell Data Systems" not in out


def test_coined_names_of_bodies_are_still_masked():
    # the private bodies of rule 9 stay masked: a coined name, an acronym, a name in apposition
    text = ("A group of companies (collectively, \"Blackmoor\") was formed. Libertine, a non-governmental human "
            "rights organisation, intervened. The company Strellwick Television AB replied, and the Respondent, "
            "Quellvane, a private company, did not.\n")
    bodies = _named_bodies(text)
    for v in ("Blackmoor", "Libertine"):
        assert v in bodies, (v, bodies)
    assert "Respondent" not in bodies
    out, _spans = _mask(text)
    assert "Blackmoor" not in out and "Libertine" not in out and "the Respondent" in out


def test_a_legal_form_glued_to_a_number_is_a_code_prefix():
    # "AG-07, AG-09": comment numbers, not the company "AG-07" with the German form AG (0.4.5 round 3 legal rule 10
    # then spread the number "07" of "AG-07" to every date and time of the dossier)
    text = ("Fourteen comments are logged, numbered AG-01 through AG-14. Open: AG-07, AG-09 and AG-10, due on "
            "2026-02-07 at 09:07. Kesterbrook Logistik AG and Quellwald Bau AG (QB) replied.\n")
    eu = [text[s:e] for s, e, k, r in enlp.rule_spans(text) if r == "eu_company"]
    assert not [v for v in eu if v.startswith("AG")], eu
    assert "Quellwald Bau" in eu and "Kesterbrook Logistik" in eu
    out, _spans = _mask(text)
    assert "AG-07, AG-09 and AG-10" in out and "2026-02-07 at 09:07" in out


def test_a_group_of_capitals_after_an_amount_is_a_measure():
    # "partner ARR": a person word before a group of capitals, but the text also writes "$2.8M ARR": a measure
    text = ("Attaching December closed partner ARR and the revised January pipeline. Dec actuals came in at $2.8M ARR "
            "(96% of target). His brother AK stated that he saw the car; AK then left.\n")
    persons = [text[s:e] for s, e, k, r in enlp.rule_spans(text) if k == "PERSON"]
    assert "ARR" not in persons
    assert "AK" in persons


# ------------------------------------------------- 2. the last check of the service reads English words as words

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
        for o in model_orgs:  # a company that only a model read (source "ner"), as the masker stores it
            d.add("ORG", o, service._safe_norm("ORG", o), source="ner")
        return code

    yield dossier
    service.reset()


def _values(code: str) -> set[str]:
    return {e["value"].lower() for e in service.entities(code)}


PROSE = ("The applicant claimed a widowed mother's allowance and relied on respect for human rights before the "
         "tribunal, which heard the appeal on Thursday and gave its decision on the completion of the inquiry.")


def test_lower_case_phrase_of_ordinary_words_stays_in_english_prose(svc_en):
    # values that only a model read, in another dossier and in the text's own dossier
    other = svc_en("first", model_orgs=["Widowed Mother's Allowance", "Human Rights Building"])
    mine = svc_en("second", people=["Ysolde Okonedo"], model_orgs=["Human Rights"])
    svc = service.default()
    assert svc.guard_output(PROSE, mine) == PROSE  # a foreign value and an own value, both in lower case
    assert not {"widowed mother's allowance", "human rights building"} & _values(mine)
    assert svc.guard_output(PROSE, other) == PROSE


def test_lower_case_part_of_a_longer_company_of_the_own_dossier_is_still_replaced(svc_en):
    # "firth mercantile" of the client "Firth Mercantile Limited" of this dossier: a real company written informally
    mine = svc_en("second", people=["Ysolde Okonedo"], orgs=["Firth Mercantile Limited"])
    svc = service.default()
    text = ("We spoke to firth mercantile about the lease, and they agreed to the completion date and to the costs "
            "of the inquiry before the tribunal.")
    out = svc.guard_output(text, mine)
    assert "firth mercantile" not in out


def test_lower_case_part_of_several_words_of_another_dossier_stays(svc_en):
    # "human rights" of "Human Rights Building, Strasbourg" and the whole value "Human Rights Watch Group" of ANOTHER
    # dossier: the words of this text, never minted
    # (review fix M01: only for values that a model alone read; see test_v046_r3_precision.py for the client names)
    svc_en("first", model_orgs=["Human Rights Building, Strasbourg", "Respect For Human Rights"])
    mine = svc_en("second", people=["Ysolde Okonedo"])
    svc = service.default()
    text = ("The court found that respect for human rights as defined in the Convention did not require a hearing "
            "before the tribunal on the completion of the inquiry.")
    assert svc.guard_output(text, mine) == text
    assert "human rights" not in _values(mine)


def test_lower_case_company_of_the_own_dossier_is_still_replaced(svc_en):
    # a company of ordinary words that the rules or the user registered in THIS dossier, written informally in
    # lower case: the whole value of several words and a one-word part stay replaced
    mine = svc_en("second", people=["Ysolde Okonedo"], orgs=["Firth Mercantile", "Halcyon Pharmacy Group"])
    svc = service.default()
    text = ("We spoke to firth mercantile about the lease, and the halcyon team agreed to the completion date and "
            "to the costs of the inquiry before the tribunal.")
    out = svc.guard_output(text, mine)
    assert "firth mercantile" not in out and "halcyon" not in out
    assert "the lease" in out and "the completion date" in out


def test_an_english_word_inside_another_dossiers_name_is_not_minted(svc_en):
    # a person read by mistake in another dossier: its first word alone is an ordinary English word, never minted
    # into this dossier (0.4.5 made "Thursday" a name here, then masked every "Thursday" of the dossier)
    svc_en("first", people=["Thursday's Brigham"])
    mine = svc_en("second", people=["Ysolde Okonedo"])
    svc = service.default()
    note = "Adding Ilse Varga and Greg Quill to Thursday's calendar invite for the review of the lease. See you Thursday."
    assert svc.guard_output(note, mine) == note
    assert svc.guard_output(PROSE, mine) == PROSE
    assert "thursday" not in _values(mine)


def test_distinctive_names_and_informal_phrases_are_still_replaced(svc_en):
    svc_en("first", people=["Orsolwen Treloar"], orgs=["Quarrington Holdings"])
    mine = svc_en("second", people=["Ysolde Okonedo"])
    svc = service.default()
    text = ("We wrote to Treloar about the timetable for the hearing, and I spoke to quarrington holdings yesterday "
            "about the disclosure of the documents and the completion statement.")
    out = svc.guard_output(text, mine)
    assert "Treloar" not in out and "quarrington" not in out
    assert service.restore_text(out, mine) == text


def test_lower_common_phrase():
    assert cg.lower_common_phrase("human rights")
    assert cg.lower_common_phrase("widowed mother's allowance")
    assert cg.lower_common_phrase("human-rights")
    assert not cg.lower_common_phrase("Human rights")
    assert not cg.lower_common_phrase("quarrington holdings")
    assert not cg.lower_common_phrase("")


# ------------------------------------------------------- 3. a rank or an office alone is no person (English set)

def _kept(text, needle, kind="PERSON", score=0.95):
    s = text.index(needle)
    e = s + len(needle)
    votes = {(s, e): frozenset({"knowledgator_ft", "urchade_v3"})}
    return [text[m.start:m.end] for m in mg.merge_ner(text, [(s, e, kind, "person", score)], lang="en",
                                                         votes=votes, vote_one_word_min=0.6, en_set=True,
                                                         model_kinds=mg.EN_SET_KINDS)]


@pytest.mark.parametrize("needle", ["Deputy Chief Constable", "Police Constable", "Assistant Chief Constable",
                                    "Lieutenant-Governor"])
def test_a_rank_alone_is_no_person_of_the_english_set(needle):
    text = f"A report was sought from the {needle} for the Quillshire area, and it was read to the panel in March."
    assert _kept(text, needle) == []


def test_a_person_with_a_rank_word_is_still_a_person():
    text = "The report of Ilse Brannock, a constable of the Quillshire force, was read to the panel in March."
    assert _kept(text, "Ilse Brannock") == ["Ilse Brannock"]


@pytest.mark.parametrize("needle,kept", [("place of residence", False), ("the family home", False),
                                         ("12 Quillfern Road", True), ("flat 4b, quillfern road", True),
                                         ("Quillfern Road, Dunvaara", True)])
def test_a_model_address_needs_a_number_or_a_name(needle, kept):
    text = f"The officers asked for the details of {needle} of each of the five applicants before the hearing."
    s = text.index(needle)
    e = s + len(needle)
    votes = {(s, e): frozenset({"knowledgator_ft", "urchade_v3"})}
    got = [text[m.start:m.end] for m in mg.merge_ner(text, [(s, e, "ADDRESS", "full address", 0.9)], lang="en",
                                                         votes=votes, en_set=True, model_kinds=mg.EN_SET_KINDS)]
    assert bool(got) == kept, got
