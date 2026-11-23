"""v0.4.5 round 2 repair (review "leaks" S8, S9, S11, S12): what is and what is not a mention of a known name.

S11: an ordinary English word in lower case in formal prose is not the person whose surname it is ("The police gave
chase"); a professional title after a possessive is not the initials of a person ("our client's CPA"). S12: capitals
glued to a digit are an exhibit mark, not initials ("Exhibits BGT1 to BGT3"). S9: the Welsh and Gaelic particles
stay inside the name after dotted initials ("R. ab Owain") and after a given name ("Calum Mac an Aba"). S8: a company
with a legal form whose name starts with a building name is a company ("Fairmead Court Management Ltd"). Invented
data only.
"""
from __future__ import annotations

from ragbase_shield.engine import Masker, MemoryStore


def _m(locale: str = "en") -> Masker:
    return Masker(MemoryStore(locale=locale), locale=locale, use_ner=False)


def test_ordinary_lower_case_word_in_formal_prose_is_not_the_person():
    text = ("Mr Osric Chase called. The police gave chase. Ms Ottilie Marsh wrote. The marsh at the rear floods. "
            "Mr Ansgar Wells signed. The wells on the land are dry.\n")
    m = _m()
    out = m.mask(text).text
    assert "gave chase" in out and "The marsh at" in out and "The wells on" in out, out
    assert "Osric" not in out and "Ottilie" not in out and "Ansgar" not in out
    assert m.unmask(out) == text


def test_the_surname_with_a_capital_or_after_a_title_is_still_the_person():
    out = _m().mask("Mr Osric Chase called. Later Chase wrote again. I spoke to mr chase on Monday.\n").text
    assert "Chase" not in out and "mr chase" not in out, out


def test_lower_case_surname_in_a_chat_is_still_the_person():
    m = _m()
    m.mask("Mr Osric Chase is the tenant.\n")
    out = m.mask("hey\nchase rang again\nsays the deed is lost\nthx\n").text
    assert "chase" not in out, out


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
