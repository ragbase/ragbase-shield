"""v0.4.5 round 2 repair (review "leaks" S8, S9, S11, S12): what is and what is not a mention of a known name.

S11: a professional title after a possessive is not the initials of a person ("our client's CPA"); the lower-case
surname word keeps the rule of 0.4 (no decision changes it). S12: capitals
glued to a digit are an exhibit mark, not initials ("Exhibits BGT1 to BGT3"). S9: the Welsh and Gaelic particles
stay inside the name after dotted initials ("R. ab Owain") and after a given name ("Calum Mac an Aba"). S8: a company
with a legal form whose name starts with a building name is a company ("Fairmead Court Management Ltd"). Invented
data only.
"""
from __future__ import annotations

from ragbase_shield.engine import Masker, MemoryStore


def _m(locale: str = "en") -> Masker:
    return Masker(MemoryStore(locale=locale), locale=locale, use_ner=False)


def test_lower_case_surname_word_keeps_the_rule_of_0_4():
    # review "leaks" S11, first part: NOT changed. 0.4 (T5) masks a lower-case word that is the surname of a person
    # of the file unless the folder shows the word in ordinary use; no decision reverses that rule.
    m = _m()
    out = m.mask("Mr Kestrel Roster signed the lease on Monday. Please send the roster to Roster today.\n").text
    assert "roster" not in out.lower().replace("kestrel", ""), out


def test_capitals_glued_to_a_digit_are_an_exhibit_mark():
    text = "Ms Brisa G. Thistlewood made the statement. Exhibits BGT1 to BGT3 are attached.\n"
    m = _m()
    out = m.mask(text).text
    assert "BGT1 to BGT3" in out and "Thistlewood" not in out, out
    assert m.unmask(out) == text


def test_a_professional_title_after_a_possessive_is_not_initials():
    text = "Mr Corvin P. Ahearne is the accountant. Our client's CPA has not signed off. The CPA agreed.\n"
    m = _m()
    out = m.mask(text).text
    assert "client's CPA" in out and "The CPA agreed" in out and "Ahearne" not in out, out


def test_welsh_and_gaelic_particles_after_initials_and_given_names():
    out = _m().mask("Buyer: R. ab Owain.\nSeller: T. Ó Floinn. The witness is Calum Mac an Aba.\n").text
    assert "ab Owain" not in out and "Owain" not in out, out
    assert "Floinn" not in out and "Mac an Aba" not in out and "Aba" not in out, out


def test_company_named_after_a_building_with_a_legal_form_is_masked():
    out = _m().mask("Fairmead Court Management Ltd wrote. Heronsgate Court Ltd is the landlord.\n").text
    assert "Fairmead" not in out and "Heronsgate" not in out, out


def test_real_courts_stay_readable_next_to_a_company():
    text = "The County Court and the Crown Court sat. The Supreme Court ruled.\n"
    assert _m().mask(text).text == text


def test_french_lower_case_name_rule_is_unchanged():
    m = _m("fr")
    m.mask("Monsieur Yann Marchand est le locataire.\n")
    a = m.mask("le marchand de biens a signé. marchand a rappelé hier.\n").text
    m2 = _m("fr")
    m2.mask("Monsieur Yann Marchand est le locataire.\n")
    assert a == m2.mask("le marchand de biens a signé. marchand a rappelé hier.\n").text


def test_short_form_without_the_covered_legal_form_in_a_chat():
    # review "leaks" S1: the form of one jurisdiction joined the stored name; the name without it is still a mention
    m = _m()
    m.mask("Lender: Exmoor Vale Building Society, roll number 7039/158260.\n")
    out = m.mask("brisa: yes. exmoor vale want the roll number 7039/158260\n").text
    assert "exmoor vale" not in out and "7039" not in out, out
    m = _m()
    m.mask("We act against Tullagreen Marine DAC.\n")
    assert "tullagreen marine" not in m.mask("ok. tullagreen marine paid today\n").text


def test_longest_lower_case_short_form_is_one_mention_and_one_word_alone_is_none():
    # review "leaks" S4
    m = _m()
    m.mask("We act against Mourneside Shield Insurance DAC.\n")
    out = m.mask("tell him to go through mourneside shield\n").text
    assert "shield" not in out and "mourneside" not in out, out
    m = _m()
    m.mask("We act for Lone Mesa Capital LLC.\n")
    out = m.mask("lone mesa has the money. the lone ranger joke was old\n").text
    assert "lone mesa" not in out and "the lone ranger joke" in out, out
