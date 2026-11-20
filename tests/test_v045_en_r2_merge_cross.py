"""0.4.5 round 2, merge of the seven groups: the points where two groups meet.

a. refs and ids: a value after a reference cue and after an identifier cue has ONE kind and ONE code in a text, and
   a reference found once after its cue is masked again where the same value is written (never half the uses).
b. people against refs and ids: staff initials of 2 to 4 capitals against acronyms of law and procedure (ET, EAT,
   CPR, HR, PM, MRN, IRB, DWP): the legal or common meaning wins, unless the group stands in a staff slot or equals
   the initials of a person masked in the same text.
c. orgs and people: the short form of a firm named after its founder and the short form of the person keep two
   codes, in every case form.
d. orgs and addr: a building word ("House", "Court", "Chambers") stays inside the address span; a mutual society
   or a company before a numbered street is an organisation span of its own, then the address.
e. addr against refs and ids: a title number next to a plot address, a DX or LP box, a PO Box with its town and
   postcode, a unit number, an account number after an address.
f. robust and people (two folders): see test_v045_en_r2_merge_folders.py.
g. precis and all: in Précis mode the new filter drops only model finds (role words, court names, rule
   citations); a span made by a rule is never dropped.
h. the speed caches of robust with all groups merged: the same output with every cache turned off.

Every name, number and address here is invented."""
from __future__ import annotations

import pytest

from ragbase_shield.engine import Masker, MemoryStore
from ragbase_shield.engine import ner as nr


def _masker() -> Masker:
    return Masker(MemoryStore(locale="en"), locale="en", use_ner=False)


def _spans(text: str):
    r = _masker().mask(text)
    return r, [(s.kind, text[s.start:s.end]) for s in r.spans]


# --- a. refs and ids: one value, one kind, one code ---------------------------------------------------------------

@pytest.mark.parametrize("text, value", [
    ("Account No. 50229471 is closed. Our ref: 50229471. Loan No. 50229471.", "50229471"),
    ("Claim No. KX-2028-71154 was paid. Policy No. KX-2028-71154 lapsed. Claim reference KX-2028-71154.",
     "KX-2028-71154"),
    ("Licence No. TQ-583310 issued. Ref TQ-583310 applies. Registration number TQ-583310.", "TQ-583310"),
    ("UCC filing no. 2028-0071935 was made. Filing No. 2028-0071935 is recorded. Ref: 2028-0071935.",
     "2028-0071935"),
    ("Order No. 6620-38 and order number 6620-38, escrow no. 6620-38.", "6620-38"),
])
def test_a_one_value_after_two_cues_has_one_kind_and_one_code(text, value):
    r, spans = _spans(text)
    hits = [k for k, v in spans if v == value]
    assert len(hits) == text.count(value), (r.text, spans)
    assert len(set(hits)) == 1, spans
    assert value not in r.text
    codes = {w for w in r.text.replace(".", " ").replace(",", " ").split() if "_" in w}
    assert len(codes) == 1, r.text


@pytest.mark.parametrize("text, value", [
    ("MRN 63019284 is the record. Patient ID 63019284. Case No. 63019284.", "63019284"),
    ("Crash ID 39027716 and Report No. 39027716.", "39027716"),
    ("Claim No. 81170294 was issued on 3 May. The insurer quoted 81170294 in its reply.", "81170294"),
])
def test_a_a_reference_found_once_is_masked_wherever_it_is_written_again(text, value):
    r, _ = _spans(text)
    assert value not in r.text, r.text


def test_a_no_half_mask_of_a_reference_inside_a_longer_token():
    text = "Claim No. 81170294 was issued. Batch 81170294-07 and 981170294 are other numbers."
    r, spans = _spans(text)
    assert ("CASE_REF", "81170294") in spans
    # the repeat never cuts a longer token: the two other numbers are left whole or masked whole
    for s in r.spans:
        before = text[s.start - 1:s.start]
        after = text[s.end:s.end + 1]
        assert not before.isalnum() and not (after == "-" and text[s.end + 1:s.end + 2].isalnum()), spans
    assert "981170294" in r.text or "981170294" in [v for _, v in spans]


# --- b. staff initials against acronyms of law and procedure -------------------------------------------------------

@pytest.mark.parametrize("text", [
    "The claim went to the ET and then to the EAT under CPR 31.",
    "HR said the PM would call. The IRB approved the MRN check.",
    "The DWP wrote to the claimant. The ET listed the hearing and the EAT refused permission.",
])
def test_b_legal_and_common_acronyms_stay_readable_in_prose(text):
    r, spans = _spans(text)
    assert spans == [], spans
    assert r.text == text


@pytest.mark.parametrize("text, group", [
    ("Fee earner: PM\nThe file is closed.", "PM"),
    ("Typist: ET\nThe file is closed.", "ET"),
    ("Prepared by: CPR\nDone.", "CPR"),
    ("Attending: KT, EAT\nWe met the client.", "EAT"),
])
def test_b_a_group_in_a_staff_slot_is_masked(text, group):
    r, spans = _spans(text)
    assert ("PERSON", group) in spans, spans


def test_b_the_initials_of_a_masked_person_are_masked_and_the_tribunal_stays():
    text = "Ms Ottilie Vane-Brockhurst met the client. The note says ET listed the case; OVB agreed."
    r, spans = _spans(text)
    assert ("PERSON", "OVB") in spans
    assert "ET listed" in r.text
    assert ("PERSON", "Ottilie Vane-Brockhurst") in spans
    codes = [w for w in r.text.replace(".", " ").replace(";", " ").split() if w.startswith("PERSON_")]
    assert len(set(codes)) == 1, r.text  # the initials take the code of the person


def test_b_a_staff_slot_value_does_not_spread_to_the_tribunal_elsewhere():
    text = "Typist: ZW\nThe ET listed it and ZW typed the order."
    r, spans = _spans(text)
    assert "The ET listed" in r.text
    assert "ZW" not in r.text


# --- c. a firm named after its founder, and the founder ------------------------------------------------------------

@pytest.mark.parametrize("text", [
    "Wexcombe Darrow LLP acts for the buyer. Mr Leopold Wexcombe is the partner. WEXCOMBE DARROW LLP signed. "
    "Mr Wexcombe signed too.",
    "Wexcombe Darrow LLP acts for the buyer. MR LEOPOLD WEXCOMBE is the partner. Wexcombe Darrow LLP signed. "
    "Mr Wexcombe signed too.",
])
def test_c_firm_and_founder_keep_two_codes_in_every_case_form(text):
    r, spans = _spans(text)
    assert "Wexcombe" not in r.text and "WEXCOMBE" not in r.text, r.text
    orgs = {r.text[i:i + 9] for i in range(len(r.text)) if r.text.startswith("COMPANY_", i)}
    people = {r.text[i:i + 8] for i in range(len(r.text)) if r.text.startswith("PERSON_", i)}
    assert len(orgs) == 1 and len(people) == 1, r.text


def test_c_short_form_defined_for_the_firm_and_title_short_form_of_the_partner():
    text = ('Brackwater Quist & Co ("Brackwater") act for the seller. Ms Imogen Brackwater, a partner, wrote. '
            "Brackwater replied. Ms Brackwater will call.")
    r, _ = _spans(text)
    assert "Brackwater" not in r.text
    assert 'COMPANY_A ("COMPANY_A")' in r.text, r.text
    assert "COMPANY_A replied" in r.text and "Ms PERSON_A will call" in r.text, r.text


# --- d. building words, organisations and addresses ----------------------------------------------------------------

@pytest.mark.parametrize("text, addr", [
    ("Send it to Thornleigh Chambers, 12 Gray's Inn Square, London WC1R 5JA.",
     "Thornleigh Chambers, 12 Gray's Inn Square, London WC1R 5JA"),
    ("Rosebrae House, 44 Ellerby Road, Leeds LS9 8RT is the home of Ms Ada Pellow.",
     "Rosebrae House, 44 Ellerby Road, Leeds LS9 8RT"),
    ("The tenant moved to Flat 2, Harrowgill Court, 9 Linnet Street, Bristol BS3 4QP.",
     "Flat 2, Harrowgill Court, 9 Linnet Street, Bristol BS3 4QP"),
])
def test_d_a_building_name_before_a_numbered_street_is_one_address(text, addr):
    _, spans = _spans(text)
    assert ("ADDRESS", addr) in spans, spans
    assert len([k for k, _ in spans if k == "ADDRESS"]) == 1


@pytest.mark.parametrize("text, org, addr", [
    ("Westbrae Building Society, 3 Quarry Court, Halifax HX1 2RB, is the lender.",
     "Westbrae Building Society", "3 Quarry Court, Halifax HX1 2RB"),
    ("Kilnmoor Credit Union, 7 Tanner Row, York YO1 6JP, made the loan.",
     "Kilnmoor Credit Union", "7 Tanner Row, York YO1 6JP"),
    ("Harland Fenbury Ltd, 3 Quarry Court, Halifax HX1 2RB, is the lender.",
     "Harland Fenbury", "3 Quarry Court, Halifax HX1 2RB"),
])
def test_d_an_organisation_before_its_office_keeps_its_own_span(text, org, addr):
    _, spans = _spans(text)
    assert ("ADDRESS", addr) in spans, spans
    assert ("ORG", org) in spans, spans


def test_d_chambers_and_court_words_outside_an_address_stay_readable():
    text = "Counsel: Kestrel Chambers. The hearing is at the County Court at Leeds."
    r, spans = _spans(text)
    assert spans == [] and r.text == text


# --- e. numbers inside an address block ----------------------------------------------------------------------------

def test_e_title_number_and_plot_address_are_two_whole_values():
    text = "Title number WYK552908, land at Plot 7, 15 Fernhill Lane, Otley LS21 3PB."
    _, spans = _spans(text)
    assert spans == [("ID_CODE", "WYK552908"), ("ADDRESS", "Plot 7, 15 Fernhill Lane, Otley LS21 3PB")]


@pytest.mark.parametrize("text, addr", [
    ("Write to PO Box 5528, Leeds LS1 1AA.", "PO Box 5528, Leeds LS1 1AA"),
    ("Post to: P.O. Box 1207, Truro TR1 2XX", "P.O. Box 1207, Truro TR1 2XX"),
    ("Remit to PO Box 4410, Austin, TX 78767.", "PO Box 4410, Austin, TX 78767"),
])
def test_e_a_po_box_with_its_town_and_postcode_is_one_address(text, addr):
    _, spans = _spans(text)
    assert [v for k, v in spans if k == "ADDRESS"] == [addr], spans


@pytest.mark.parametrize("text, expect", [
    ("DX 52018 Harrogate. Our ref: AB/5518.", [("ADDRESS", "DX 52018 Harrogate"), ("CASE_REF", "AB/5518")]),
    ("LP 33 Bristol 2. Our ref: AB/5518.", [("ADDRESS", "LP 33 Bristol 2"), ("CASE_REF", "AB/5518")]),
    ("Apt 5B, 220 Larch Avenue, Albany, NY 12203. Account No. 66310942.",
     [("ADDRESS", "Apt 5B, 220 Larch Avenue, Albany, NY 12203"), ("ACCOUNT_NUMBER", "66310942")]),
    ("Unit 14, Brackenfold Business Park, Hull HU5 2TT. Unit 14 is let on a lease.",
     [("ADDRESS", "Unit 14, Brackenfold Business Park, Hull HU5 2TT")]),
])
def test_e_box_unit_and_account_numbers_next_to_an_address(text, expect):
    _, spans = _spans(text)
    assert spans == expect, spans


# --- g. Précis: the filter drops model finds only -----------------------------------------------------------------

class _Backend:
    name = "callable:r2merge"

    def __init__(self, finds):
        self.finds = list(finds)
        self.labels = {"company": "ORG", "person": "PERSON"}
        self.thresholds = {label: 0.4 for label in self.labels}

    def predict(self, chunks):
        out = []
        for ch in chunks:
            spans = []
            for surface, label, score in self.finds:
                i = ch.find(surface)
                while i >= 0:
                    spans.append(nr.NerSpan(i, i + len(surface), label, score))
                    i = ch.find(surface, i + 1)
            out.append(spans)
        return out


def _precis(finds) -> Masker:
    m = Masker(MemoryStore(locale="en"), locale="en", language="en", use_ner=False)
    m.use_ner = True
    m._backend = _Backend(finds)
    m._backend_tried = True
    return m


PRECIS_TEXT = (
    "Claim No. K00LS552. In the County Court at Leeds (Business and Property List), Halverby Freight Ltd, "
    "Claimant, v Mr Corvin Okafor-Lisle of 12 Mill Lane, Otley LS21 3PB, Defendant. Under CPR 36.17 and "
    "rule 3.4(2)(a) of the Civil Procedure Rules 1998 the Claimant asks for costs.\nFee earner: ZW\n"
    "Halverby Freight Ltd, Account No. 70219934, paid on 3 May 2027."
)


def test_g_model_finds_that_are_only_legal_words_leave_the_rapide_output_unchanged():
    rapide = _masker().mask(PRECIS_TEXT).text
    legal_only = [("County Court at Leeds", "company", 0.9), ("Business and Property List", "company", 0.8),
                  ("Claimant", "company", 0.8), ("Defendant", "person", 0.7), ("CPR", "company", 0.7),
                  ("Civil Procedure Rules", "company", 0.8)]
    precis = _precis(legal_only).mask(PRECIS_TEXT).text
    assert precis == rapide


def test_g_rule_spans_survive_a_model_find_that_overlaps_a_court_or_a_rule():
    finds = [("Leeds (Business and Property List), Halverby Freight", "company", 0.9),
             ("CPR 36.17 and rule 3.4(2)(a) of the Civil Procedure Rules 1998 the Claimant", "company", 0.8)]
    r = _precis(finds).mask(PRECIS_TEXT)
    for value in ("K00LS552", "Halverby", "Corvin", "Okafor-Lisle", "12 Mill Lane", "ZW", "70219934"):
        assert value not in r.text, (value, r.text)
    for law in ("County Court at Leeds", "CPR 36.17", "rule 3.4(2)(a) of the Civil Procedure Rules 1998",
                "Claimant", "Defendant"):
        assert law in r.text, (law, r.text)


def test_g_a_real_model_name_next_to_a_court_is_still_masked():
    r = _precis([("Ysolt Penmarric", "person", 0.95), ("Upper Tribunal", "company", 0.8)]).mask(
        "Ysolt Penmarric appealed to the Upper Tribunal (Lands Chamber) under rule 3.4 of its rules.")
    assert "Ysolt" not in r.text and "Penmarric" not in r.text, r.text
    assert "Upper Tribunal (Lands Chamber)" in r.text, r.text


# --- h. the speed caches with all groups merged ---------------------------------------------------------------------

CACHE_TEXTS = [
    PRECIS_TEXT,
    "From: CR\nRef: CR/AB/2027-0042\nCorvin Rathmell (CR) wrote to Brisa Sowerton. Loop Sowerton in.\nSigned: CR\n",
    "Prepared by: Ottilie Vane-Brockhurst (OVB)\nAttending: KT, OVB\nThe ET listed the case. OVB said Seán Ó "
    "Murchadha and Niamh Nic Giolla Phádraig will attend. MRN 63019284 and Patient ID 63019284.",
    "Westbrae Building Society, 3 Quarry Court, Halifax HX1 2RB, lends to Kilnmoor Ltd. Write to PO Box 5528, "
    "Leeds LS1 1AA. DX 52018 Harrogate. Tremlow v Ashgate [1994] 2 WLR 77 was cited; Mr Tremlow is our client.",
    "hey\nspoke to corvin about the escrow\nkeep base pay as is, loop in the team\nthx",
    "| Name | Ref | Amount |\n| Brisa Sowerton | KX-2028-71154 | £12,400 |\n| Halverby Freight Ltd | 6620-38 | $9,100 |\n"
    "Order No. 6620-38 and Claim No. KX-2028-71154 were paid. The Respondent, Wexcombe Darrow LLP, agrees.",
]


class _Off(list):
    """A one-slot memo that never remembers (the cache turned off)."""

    def __getitem__(self, i):
        return None

    def __setitem__(self, i, v):
        return None


def _mask_all() -> list[str]:
    m = _masker()  # one masker for all texts: the caches are warm from the text before
    out = [m.mask(t).text for t in CACHE_TEXTS]
    out += [_masker().mask(t).text for t in reversed(CACHE_TEXTS)]
    return out


def test_h_the_output_is_the_same_with_every_speed_cache_turned_off(monkeypatch):
    from ragbase_shield.engine import detectors as det
    from ragbase_shield.engine import detectors_en_ids as dei
    from ragbase_shield.engine import en_cross_guard as cg
    from ragbase_shield.engine import en_model_legal as eml
    from ragbase_shield.engine import en_people as enp
    from ragbase_shield.engine import en_people_r2 as enr2
    from ragbase_shield.engine import locale as lc
    from ragbase_shield.engine import masker as mk

    with_caches = _mask_all()
    monkeypatch.setattr(det, "_us_addr_matches", det._us_addr_matches.__wrapped__)
    monkeypatch.setattr(mk, "_casual_text", mk._casual_text.__wrapped__)
    monkeypatch.setattr(enp, "_parse", enp._parse.__wrapped__)
    monkeypatch.setattr(enr2, "_given_like_en", enr2._given_like_en.__wrapped__)
    monkeypatch.setattr(cg, "dictionary_word", cg.dictionary_word.__wrapped__)
    monkeypatch.setattr(lc, "_LAST_SCORES", _Off([None]))
    monkeypatch.setattr(dei, "_LAST_FRENCH", _Off([None]))
    monkeypatch.setattr(mk, "_LINE_MEMO", _Off([None]))
    monkeypatch.setattr(mk.Masker, "_en_legal_spans", lambda self, text: eml.legal_spans(text))
    # the clear functions of drop_text_caches must still work on the plain functions
    monkeypatch.setattr(mk, "drop_text_caches", lambda: None)
    without = _mask_all()
    assert without == with_caches


def test_h_the_precis_legal_spans_keep_no_client_text_after_a_call():
    m = _precis([("County Court at Leeds", "company", 0.9)])
    m.mask(PRECIS_TEXT)
    assert getattr(m, "_eml_cache", None) is None
