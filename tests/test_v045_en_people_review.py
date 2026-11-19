"""v0.4.5, English person names: the defects of the hostile review of the "people" rules, one test or more each.

- B1, B2: no rule of ``en_people`` may take time that grows with the square of a line's length (a label regex on
  a long run of spaces, many initials or names on one very long line, a very long e-mail header line);
- B3: "(XX)" after a defined term is not a person; only "Full Name (XX)" right after that person's own name
  declares initials;
- S1: a rate, hours or a date after two capitals count only in a cell of a time line, never in a sentence ("the US
  $5 million claim", "EU 27 member states"); a common abbreviation needs a label or a whole time-entry row;
- S2: in a paragraph that starts in lower case, a known first name that is also an English word ("drew", "miles")
  needs a chat cue (a greeting, a vocative, a verb after it);
- S3: a given name before a known surname that is also an English word ("Smith", "Brown") is part of the name
  inside a sentence;
- S4: a first name followed by a place word ("Clifford Castle") or after "in" / "near" is a place; county names
  are not in the broad first-name list;
- S5: a party label ("Defendant:", "Claimant:") takes a company too: a person there needs a known first name;
- S6: "Supervising partner:", "Note taken by:", "cc:", a quoted display name, a person label with the name in
  capitals;
- S7: three-letter first names confirmed by two national name lists.

Invented data only. French text never reaches this code (see the last tests).
"""
from __future__ import annotations

import time

from ragbase_shield.engine import Masker, MemoryStore, locale as lc

INTRO = ("From: Imelda Quarrie <i.quarrie@thornhallow.example>\nTo: Cosmo Venning <c.venning@client.example>\n"
         "Subject: File\n\nDear Cosmo,\n\nOwain Brown, Una Sorley, Esme Underhill, Moira Ashdown, Simone Padgett-Ashe "
         "and Rhian Kemp will join the call. Drew Kellaway and Miles Ferrand send apologies.\n\nKind regards,\n"
         "Imelda Quarrie\n")


def _masker(lang: str = "en") -> Masker:
    return Masker(MemoryStore(locale=lang), locale=lang, use_ner=False)


def _run(texts: list[str], lang: str = "en") -> tuple[str, list[str]]:
    m = _masker(lang)
    res = None
    for t in texts:
        res = m.mask(t)
    last = texts[-1]
    return res.text, [last[s.start:s.end] for s in res.spans if s.kind == "PERSON"]


# --- B1, B2: speed on long lines --------------------------------------------------------------------------------

def test_label_regex_is_linear_on_a_long_run_of_spaces():
    from ragbase_shield.engine import en_people as enp
    t0 = time.perf_counter()
    enp._INI_LABEL_RE.search("Author" + " " * 60000 + "y")
    assert time.perf_counter() - t0 < 1.0


def test_many_initials_on_one_long_line_stay_fast():
    from ragbase_shield.engine import en_people as enp
    from ragbase_shield.engine.masker import _initials_context
    persons = enp.people([("Imelda Quarrie", None, True)])
    short = ("Author: IQ. " + "IQ " * 1500)[:4000]
    long = ("Author: IQ. " + "IQ " * 15000)[:40000]
    t0 = time.perf_counter()
    a = enp.initials_mentions(short, persons, base_context=_initials_context)
    t1 = time.perf_counter()
    c = enp.initials_mentions(long, persons, base_context=_initials_context)
    t2 = time.perf_counter()
    assert a and c
    assert t2 - t1 < 3.0
    assert (t2 - t1) < 40 * max(t1 - t0, 0.002)  # ten times the text: far less than a hundred times the time


def test_long_header_line_and_long_lower_case_line_stay_fast():
    from ragbase_shield.engine import en_people as enp
    persons = enp.people([("Imelda Quarrie", None, True)])
    header = "To: " + "imelda " * 25000 + "<iq@thornhallow.example>\n"  # one header line of 175,000 characters
    chat = "hey imelda " * 20000
    t0 = time.perf_counter()
    enp.lowercase_mentions(header, persons, common_ok=lambda *a: True, is_common=lambda t: False)
    got = enp.lowercase_mentions(chat, persons, common_ok=lambda *a: True, is_common=lambda t: False)
    assert time.perf_counter() - t0 < 3.0
    assert len(got) == 20000


# --- B3: brackets --------------------------------------------------------------------------------------------------

def test_defined_term_in_brackets_is_not_initials():
    text = ("The Asset Purchase Agreement (SPA) is dated 2 March 2026. Under clause 4 of the SPA the price is "
            "fixed. The Escrow Letter (RK) and the RK schedule are attached.")
    out, persons = _run([INTRO, text])
    assert "(SPA)" in out and "of the SPA" in out
    assert "(RK)" in out and "the RK schedule" in out
    assert not persons


def test_initials_declared_after_the_own_name():
    text = "Rhian Kemp (RK) took the call. RK will draft the reply by Friday."
    out, persons = _run([INTRO, text])
    assert "(RK)" not in out and "RK will" not in out


# --- S1: time and billing contexts only in cells -----------------------------------------------------------------

def test_amounts_and_numbers_after_abbreviations_in_a_sentence():
    text = ("The US $5 million claim was compromised. Costs were put at US $2.4 million.\n"
            "All EU 27 member states adopted the directive.\n"
            "MA 14/09/2026 meeting moved, see the revised agenda.")
    out, persons = _run([INTRO, text])
    assert "The US $5 million" in out and "at US $2.4" in out
    assert "All EU 27 member" in out
    assert "MA 14/09/2026" in out
    assert not persons


def test_initials_in_cells_of_a_time_sheet():
    sheet = ("Date        Who   Hours   Rate     Narrative\n"
             "04/03/2026  RK    1.1     £240     Reviewing the lease\n"
             "05/03/2026  RK    0.2     £240     Email to client\n")
    out, persons = _run([INTRO, sheet])
    assert persons.count("RK") == 2


def test_function_word_initials_in_a_whole_time_row():
    intro = INTRO.replace("Rhian Kemp", "Annika Noakes")
    row = "Date        Who   Hours   Rate\n11/03/2026  AN    0.6     $410\n"
    out, persons = _run([intro, row])
    assert "AN" in persons


# --- S2: lower-case words that are also first names ----------------------------------------------------------------

def test_lower_case_english_words_are_not_people_without_a_cue():
    text = ("so the agents drew up a fresh plan and the depot is about 4 miles from the station.\n"
            "we can talk about it on monday\n")
    out, persons = _run([INTRO, text])
    assert "drew up" in out and "4 miles from" in out


def test_lower_case_word_name_with_a_cue_is_the_person():
    text = "hey drew, the depot plan is fine.\nmiles rang this morning about the keys\n"
    out, persons = _run([INTRO, text])
    assert "hey drew" not in out and "miles rang" not in out


# --- S3: given names before a surname that is an English word ------------------------------------------------------

def test_given_name_before_a_known_word_surname():
    text = "The tenancy was signed by Nerys Brown and by her son, Tegid Brown, on 3 April 2026."
    out, persons = _run([INTRO, text])
    assert "Nerys Brown" in persons and "Tegid Brown" in persons


def test_word_surname_keeps_a_sentence_start_verb_out():
    text = "Mark Brown as absent on the sheet."
    out, persons = _run([INTRO, text])
    assert "Mark Brown" not in persons


# --- S4: places --------------------------------------------------------------------------------------------------

def test_first_name_and_a_place_word_is_a_place():
    text = "The site visit is at Clifford Castle, then the crossing from Avery Quay to the island."
    out, persons = _run([INTRO, text])
    assert "Clifford Castle" in out and "Avery Quay" in out


def test_lone_first_name_after_in_or_near_is_a_place():
    text = "The couple lived in Florence for ten years and kept a flat near Adelaide."
    out, persons = _run([INTRO, text])
    assert "in Florence" in out and "near Adelaide" in out


def test_county_names_are_not_broad_first_names():
    names = lc.bundle("en").all_first_names
    assert "essex" not in names and "mayo" not in names
    assert "ulf" in names and "ivo" in names  # S7: three-letter names confirmed by two national lists


# --- S5, S6: labels ------------------------------------------------------------------------------------------------

def test_party_label_with_a_company_is_not_a_person():
    text = "Defendant: Rolls Royce\nRespondent: Harrowgate Freight\nClaim no: KB-2026-000418\n"
    out, persons = _run([INTRO, text])
    assert "Rolls Royce" not in persons and "Harrowgate Freight" not in persons  # a company rule may mask them
    assert "Rolls Royce" in out


def test_party_label_with_a_person_is_masked():
    text = "Claimant: Siobhan Ellery\nDefendant: Bethan Rookwood\n"
    out, persons = _run([INTRO, text])
    assert "Siobhan Ellery" not in out and "Bethan Rookwood" not in out


def test_more_initials_labels():
    text = "Supervising partner: IQ\nAttendance note taken by: RK\ncc: IQ, RK\n"
    out, persons = _run([INTRO, text])
    assert persons.count("IQ") == 2 and persons.count("RK") == 2


def test_quoted_display_name_of_a_header():
    text = 'From: "imelda" <imelda.q@mailbox.example>\nSent: 4 March 2026\n\nsee you at 3\n'
    out, persons = _run([INTRO, text])
    assert '"imelda"' not in out


def test_person_label_with_a_name_in_capitals():
    text = "WITNESS: NERYS BROWN\nOCCUPATION: retired teacher\n"
    out, persons = _run([INTRO, text])
    assert "NERYS BROWN" in persons


# --- French never reaches the English rules --------------------------------------------------------------------------

def test_french_defined_terms_and_amounts_unchanged():
    fr_intro = "Maître Romane Sauvat représente Mme Ursule Sabatier et M. Rémi Kerlo."
    text = ("Le Protocole d'accord (RK) a été signé. Le RK prévoit 5 millions d'euros. "
            "Défendeur : Rolls Royce\nUS 27 millions\n")
    out, persons = _run([fr_intro, text], lang="fr")
    assert "Rolls Royce" in out and "US 27 millions" in out


def test_french_lower_case_words_unchanged():
    fr_intro = "Maître Romane Sauvat représente Mme Ursule Sabatier et M. Rémi Kerlo."
    text = "bonjour romane, la rose du jardin a été vendue.\n"
    out, _persons = _run([fr_intro, text], lang="fr")
    assert "la rose du jardin" in out
