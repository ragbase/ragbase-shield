"""Round 3, fixes of the code review (group "prose"): the legal prose rules of the English engine.

Files: ``engine/en_legal_prose.py``, ``engine/en_people_r2.py`` and ``locale._rank_noun``. One block per review item
(HUB_REVIEW_TRIAGE.md). Each block has the case that was wrong before the fix and a control that must keep its
behaviour (what must still be masked, or what must still stay readable). Invented names, firms, streets and
numbers only; the courts, the public bodies and the legal forms are real public names.
"""
from __future__ import annotations

from ragbase_shield.engine import Masker, MemoryStore
from ragbase_shield.engine import en_cross_guard
from ragbase_shield.engine import en_legal_prose as enlp
from ragbase_shield.engine import en_people_r2 as enr2
from ragbase_shield.engine import locale as lc


def _mask(text: str):
    m = Masker(MemoryStore(locale="en"), locale="en", use_ner=False)
    res = m.mask(text)
    return res.text, [(s.kind, text[s.start:s.end]) for s in res.spans]


def _values(spans, kind="PERSON"):
    return [v for k, v in spans if k == kind]


def _rule(text: str, kind: str, protected=None):
    spans = enlp.rule_spans(text) if protected is None else enlp.rule_spans(text, protected)
    return [text[s:e] for s, e, k, _r in spans if k == kind]


# --------------------------------------------------------------------------------------------------------------
# L05: the word list of armed groups holds general words only
# --------------------------------------------------------------------------------------------------------------

def test_l05_armed_word_list_holds_no_proper_name():
    # every word is an English dictionary word or an adjective of a doctrine ("-ist", "-ic"): never a region
    for w in enlp._ARMED_WORDS:
        assert en_cross_guard.dictionary_word(w) or w.endswith(("ist", "ic")), w


def test_l05_control_an_armed_group_with_its_acronym_is_still_masked():
    text = ("He was accused of membership of the ZLK (the Zembla Liberation Army), an illegal armed organisation. "
            "The ZLK claimed the attack.\n")
    orgs = _rule(text, "ORG")
    assert orgs.count("ZLK") >= 2 and "Zembla Liberation Army" in orgs


# --------------------------------------------------------------------------------------------------------------
# L06: a surname that is also a dictionary word, after a rank or after dotted initials
# --------------------------------------------------------------------------------------------------------------

def test_l06_a_dictionary_word_surname_after_a_rank_is_a_person():
    b = lc.bundle("en")
    for word in ("Tallow", "Lamb", "Deacon"):
        assert not lc._rank_noun(word, b)
    out, spans = _mask("Major Tallow gave evidence on the second day. Corporal Lamb drove the vehicle.\n")
    people = _values(spans)
    assert "Tallow" in people and "Lamb" in people


def test_l06_control_a_rank_word_and_a_noun_of_legal_english_is_no_person():
    b = lc.bundle("en")
    for word in ("Punishment", "Crimes", "Sector", "Assembly", "Plan", "Medicine", "Contractor", "Bedroom", "Tier",
                 "Selection", "Concentration", "Dining", "Command", "Directorate", "Council", "Headquarters"):
        assert lc._rank_noun(word, b)
    out, spans = _mask("The Committee on Corporal Punishment met. The Major Crimes unit and the Private Sector "
                       "were heard.\n")
    people = " ".join(_values(spans))
    assert "Punishment" not in people and "Crimes" not in people and "Sector" not in people
    assert "Corporal Punishment" in out and "Major Crimes" in out and "Private Sector" in out


def test_l06_a_dictionary_word_surname_after_initials_before_a_comma_or_a_verb():
    for text in ("The lease was signed by R.Q. Tallow, the tenant of the flat.\n",
                 "On that day J.K. Tallow was arrested by the police.\n",
                 "The notice was served on behalf of the landlord by:\nR.Q. Tallow\n"):
        spans = enr2.dotted_initial_names(text)
        assert [text[s:e] for s, e in spans] and all("Tallow" in text[s:e] for s, e in spans), text


def test_l06_control_a_new_sentence_after_initials_is_no_surname():
    text = "Three of them were injured, including Q.Z. According to the medical report, Q.Z. had a bruise.\n"
    assert not [text[s:e] for s, e in enr2.dotted_initial_names(text) if "According" in text[s:e]]
    for text in ("The draft is followed by Schedules A, B and C. Pagination in this copy matches the original.\n",
                 "The note was written by Ilmar Vrennock (brief) and T. Corrected in this draft: the second line.\n",
                 "She runs the Retail Lending P&L. Coverage is shared across the general accounts.\n",
                 "REPORT: Rising Cost for U.S. Households\n\nA new study was published.\n"):
        assert enr2.dotted_initial_names(text) == [], text


# --------------------------------------------------------------------------------------------------------------
# M03: the number of a clause or a dotted date before a group of capitals is no amount
# --------------------------------------------------------------------------------------------------------------

def test_m03_a_clause_number_before_initials_does_not_drop_the_person():
    text = ("As recorded under clause 4.2 QZ telephoned the office. QZ stated that he saw the car. On 12.03 QZ "
            "left the house. His brother QZ confirmed it.\n")
    assert _rule(text, "PERSON").count("QZ") == 4


def test_m03_control_a_group_after_a_real_amount_is_a_measure():
    text = ("Dec actuals came in at $2.8M ARR (96% of target). The uptime was 99.5% SLA for the month. The closed "
            "partner ARR was flat.\n")
    people = _rule(text, "PERSON")
    assert "ARR" not in people and "SLA" not in people


def test_m03_a_person_named_by_a_title_keeps_the_other_uses():
    text = "Mr KD paid the rent late. The rate rose to 5% KD said. KD telephoned the office the next day.\n"
    assert _rule(text, "PERSON").count("KD") >= 2


# --------------------------------------------------------------------------------------------------------------
# L12: capitals after a courtesy title, and a group declared in brackets after a person word
# --------------------------------------------------------------------------------------------------------------

def test_l12_two_or_three_capitals_after_a_courtesy_title():
    text = "The court heard Mr KD in private. The report of Ms TRW of 3 May 2031 was read. It was sent to Mrs GV.\n"
    people = _rule(text, "PERSON")
    assert "KD" in people and "TRW" in people and "GV" in people


def test_l12_a_group_declared_after_a_person_word_is_that_person():
    text = ("The applicant lived with her partner (\"QZ\") in Lindau. QZ telephoned the office twice. The police "
            "questioned QZ about the car.\n")
    assert _rule(text, "PERSON").count("QZ") >= 2


def test_l12_control_a_declared_acronym_of_a_body_is_no_person():
    text = ("The Data Quorum Panel (the \"DQP\") met in May. The DQP stated that the request was late. DQP "
            "confirmed the decision.\n")
    assert "DQP" not in _rule(text, "PERSON")


def test_l12_control_a_roman_numeral_after_a_title_is_no_person():
    assert "II" not in _rule("The estate of Mr II was not concerned.\n", "PERSON")


# --------------------------------------------------------------------------------------------------------------
# L07: bodies of several states and acronyms of public use
# --------------------------------------------------------------------------------------------------------------

def test_l07_world_bodies_are_no_private_bodies():
    text = ("The report of the WHO (World Health Organization) was cited. The applicant relied on the IMX "
            "(International Maritime Exchange Organization) and on the Ravenel Pact, an intergovernmental "
            "organisation. The WHO and the IMX replied.\n")
    orgs = _rule(text, "ORG")
    assert "WHO" not in orgs and "IMX" not in orgs and "Ravenel Pact" not in orgs
    assert not any("Organization" in o for o in orgs)


def test_l07_control_a_private_body_with_its_acronym_is_masked():
    text = ("He was a member of the PKX (the Ravenel Workers' Party). The PKX is banned. Fairtrial Watch, a "
            "non-governmental organisation, intervened.\n")
    orgs = _rule(text, "ORG")
    assert orgs.count("PKX") >= 2 and "Ravenel Workers' Party" in orgs and "Fairtrial Watch" in orgs


def test_l07_control_a_private_body_with_a_public_modifier_is_masked():
    # repair of the fix: "international" or "regional" alone does not make a body public
    for text, name in (
        ("Kelvaro Relief, an international non-governmental organisation, lodged a complaint.\n", "Kelvaro Relief"),
        ("Tarnquist Lines, an international shipping company, chartered the vessel.\n", "Tarnquist Lines"),
        ("The foundation Marrowfield Regional paid the grant.\n", "Marrowfield Regional"),
        ("Halvick Watch, a regional human rights organisation, intervened.\n", "Halvick Watch"),
        ("The association Durnov International brought the claim.\n", "Durnov International"),
        ("He joined the ISX (International Solidarity Movement) in 2030.\n", "International Solidarity Movement"),
    ):
        assert name in _rule(text, "ORG"), text
        out, _spans_ = _mask(text)
        assert name.split()[0] not in out or name.startswith("International"), text
    assert not enlp._public_mod_name("Marrowfield Regional")
    assert not enlp._public_mod_name("International Shipping Company")
    assert not enlp._public_mod_name("International News Agency")
    assert enlp._public_mod_name("International Maritime Exchange Organization")


def test_l07_a_private_kind_or_a_field_word_keeps_the_body_private():
    # second repair (independent check): the name test of a body of states is not applied after the kind word of a
    # private body, and an apposition of a body of states holds only general words of international law
    for text, name in (
        ("The foundation International Sarnowe Organisation paid the grant.\n", "International Sarnowe Organisation"),
        ("International Kendrith Organisation, a charitable foundation, paid the grant.\n",
         "International Kendrith Organisation"),
        ("Varnock Relief, an international humanitarian organisation, sent a team.\n", "Varnock Relief"),
        ("Corvenna Aid, a regional development organisation, opened an office.\n", "Corvenna Aid"),
    ):
        assert name in _rule(text, "ORG"), text
        out, _spans_ = _mask(text)
        assert name.split()[-2 if name.startswith("International") else 0] not in out, text


def test_l07_control_a_body_of_states_in_an_apposition_stays_readable():
    for text in ("The Zornvale Accord, a regional intergovernmental organisation, replied.\n",
                 "The Merrowind Pact, a specialised international organisation, replied.\n",
                 "The Ostrevald Union, an international organisation, replied.\n"):
        assert _rule(text, "ORG") == [], text
    # the name of a body of states after "the organisation" is still skipped
    assert _rule("The organisation International Maritime Exchange Organization replied.\n", "ORG") == []


# --------------------------------------------------------------------------------------------------------------
# L08: an ordinary word after a kind noun
# --------------------------------------------------------------------------------------------------------------

def test_l08_a_word_after_a_comma_or_an_ordinary_word_is_no_body():
    text = ("He joined the union, Vrennock said, in 2029. At the meeting of the party Members voted against the "
            "motion. Vrennock left and the Members stayed.\n")
    orgs = _rule(text, "ORG")
    assert "Vrennock" not in orgs and "Members" not in orgs


def test_l08_control_named_bodies_are_still_masked():
    text = ("He was charged with membership of an illegal armed organisation, the Ravenel Liberation Front (the "
            "RLF). He wrote for the newspaper Kuranta Pollna and joined the party Dev-Kor. The applicant was "
            "helped by an NGO, Fairtrial Watch, in 2030. The non-governmental organisation Lodestar and the "
            "Advice Unit intervened.\n")
    orgs = _rule(text, "ORG")
    assert "Lodestar" in orgs
    assert "Ravenel Liberation Front" in orgs and "RLF" in orgs
    assert "Kuranta Pollna" in orgs and "Dev-Kor" in orgs and "Fairtrial Watch" in orgs


# --------------------------------------------------------------------------------------------------------------
# L10: marks of orders and sections, and the letter of a place
# --------------------------------------------------------------------------------------------------------------

def test_l10_marks_of_orders_sections_and_places_are_no_person():
    text = ("The application was made under O. 53 of the Rules. The duty is set out in subparagraph A. of the "
            "notice. She lived in the town of N. with her family and worked in the village K. for a year.\n")
    assert _rule(text, "PERSON") == []


def test_l10_control_an_initial_inside_a_sentence_is_a_person():
    text = "She met with M. on 2 July. The children P. and J. were taken into care.\n"
    people = _rule(text, "PERSON")
    assert "M" in people and "P" in people and "J" in people


# --------------------------------------------------------------------------------------------------------------
# L11: nothing is learned from protected text, and a letter is not spread to the mark of a judge
# --------------------------------------------------------------------------------------------------------------

def test_l11_the_letter_of_a_person_is_not_spread_to_the_mark_of_a_judge():
    text = ("Mr J was heard in private. In the earlier case Vrennock J. held that the notice was valid. The "
            "police questioned J. about the car.\n")
    spans = [(s, e) for s, e, k, _r in enlp.rule_spans(text) if k == "PERSON" and text[s:e] == "J"]
    places = [text[max(0, s - 9):s] for s, e in spans]
    assert not any(p.endswith("Vrennock ") for p in places)
    assert len(spans) == 2  # "Mr J" and "questioned J."
    text = "Mr J was heard in private. Neither J. nor the applicant was present. As J. opposed it, the case ended.\n"
    assert _rule(text, "PERSON").count("J") == 3
    # a given name and the initial of the surname is no judge: the letter of "Ms W" is still spread
    text = "Ms W was heard in private. The note was sent to Zalvina W. The next day Zalvina J. replied to Mr J.\n"
    people = _rule(text, "PERSON")
    assert "Zalvina W" in people or people.count("W") == 2


def test_l11_nothing_is_learned_on_protected_text():
    text = ("See the case of the PKX (the Ravenel Workers' Party) v. Ruritania. The PKX is named in the report. "
            "Mr K was cited there. The witness K. was not heard.\n")
    assert "PKX" in _rule(text, "ORG") and "K" in _rule(text, "PERSON")
    cut = text.index("The PKX is named")
    k0 = text.index("Mr K")
    protected = [(0, cut), (k0, k0 + 20)]
    assert _rule(text, "ORG", protected) == []
    people = [(s, e) for s, e, k, _r in enlp.rule_spans(text, protected) if k == "PERSON"]
    assert all(s >= k0 + 20 for s, e in people)  # "the witness K." is read on its own, "Mr K" is not learned


class _Index:
    def __init__(self, spans):
        self.spans = spans

    def overlaps(self, s, e):
        return any(a < e and s < z for a, z in self.spans)


def test_l11_the_span_index_of_the_masker_is_accepted():
    text = "He was a member of the PKX (the Ravenel Workers' Party). The PKX is banned.\n"
    assert _rule(text, "ORG", _Index([(0, text.index("The PKX"))])) == []
    assert _rule(text, "ORG", _Index([])) == _rule(text, "ORG")


# --------------------------------------------------------------------------------------------------------------
# L17: the short name of a company
# --------------------------------------------------------------------------------------------------------------

def test_l17_an_ordinary_word_a_place_or_an_acronym_is_no_alias():
    assert not enlp._alias_of("Finance", "Velmarra Finance")
    assert not enlp._alias_of("EU", "EU Velmarra")
    assert not enlp._alias_of("Lubbock", "Velmarra Lubbock")
    assert not enlp._alias_of("Dr", "Druvenko Teknik")  # the start of a word needs 3 letters
    text = ("Velmarra Finance Oy ('Finance') brought an action. The Finance Committee of the Parliament and the "
            "Finance department were heard.\n")
    orgs = _rule(text, "ORG")
    assert "Finance" not in orgs and "Velmarra Finance" in " ".join(orgs)


def test_l17_control_a_word_of_the_name_and_its_initials_are_aliases():
    assert enlp._alias_of("Druvenko", "Druvenko Teknik")
    assert enlp._alias_of("VF", "Velmarra Finance")
    text = "Druvenko Teknik sp. z o.o. (' Druvenko ') brought an action. The court heard Druvenko on 3 May 2031.\n"
    assert _rule(text, "ORG").count("Druvenko") >= 2


def test_l17_control_a_declared_alias_that_is_the_start_of_a_word_of_the_name_is_masked():
    # repair of the fix: the text declares the short name, so it is an alias in every use
    assert enlp._alias_of("Brenlox", "Brenloxa Systems")
    assert enlp._alias_of("Druvenko", "Druvenkoex Teknik")
    text = "Brenloxa Systems Oy ('Brenlox') brought an action. The Commission rejected the offer of Brenlox.\n"
    assert _rule(text, "ORG").count("Brenlox") == 2
    out, _spans_ = _mask(text)
    assert "Brenlox" not in out


# --------------------------------------------------------------------------------------------------------------
# L18: a person's name before the street, and a year before a capital word
# --------------------------------------------------------------------------------------------------------------

def test_l18_a_name_with_particles_before_the_street_is_no_part_of_the_address():
    text = "The notice was sent to:\nJan van der Vrennock, Kerkstraat 12, 9999 XZ Wendelvaart, Netherlands\n"
    spans = [text[s:e] for s, e in enlp.eu_address_spans(text)]
    assert spans == ["Kerkstraat 12, 9999 XZ Wendelvaart, Netherlands"]


def test_l18_a_year_and_an_ordinary_word_are_no_postcode_and_town():
    text = "The rules are set out in:\nAnnex 3, 2019 Regulation, France.\n"
    assert enlp.eu_address_spans(text) == []


def test_l18_control_a_street_with_a_particle_and_a_postcode_like_a_year():
    text = ("Its office is at 41, rue de la Gare, L-2710 Vaudrange, Luxembourg. The agent lives at Meir 14, "
            "2000 Hovelgem, Belgium.\n")
    spans = [text[s:e] for s, e in enlp.eu_address_spans(text)]
    assert "41, rue de la Gare, L-2710 Vaudrange, Luxembourg" in spans
    assert "Meir 14, 2000 Hovelgem, Belgium" in spans


# --------------------------------------------------------------------------------------------------------------
# L20: capitals and small letters outside A to Z
# --------------------------------------------------------------------------------------------------------------

def test_l20_names_and_person_words_with_letters_outside_a_to_z():
    text = ("She lived with her fiancé, Zdenka Petrovna, in Lindau. The Šimunek family moved in 2030. The applicant "
            "was represented by Öldenmark and Vrennock, solicitors in Lindau. Mr Ö.Élouard wrote to the court.\n")
    people = _rule(text, "PERSON")
    assert "Zdenka Petrovna" in people and "Šimunek" in people and "Ö.Élouard" in people
    assert "Öldenmark and Vrennock" in _rule(text, "ORG")
    assert enr2._SECOND_SURNAME_RE.match(" Élouard,") is not None
    assert enlp._POSTNOMINAL_RE.search("as Élouard LJ said") is not None


def test_l20_control_plain_names_are_read_as_before():
    text = ("She lived with her brother, Tavrek Olminsky, in Lindau. The Olminsky family moved in 2030. The "
            "applicant was represented by Quorinne and Vrennock, solicitors in Lindau.\n")
    assert "Tavrek Olminsky" in _rule(text, "PERSON") and "Olminsky" in _rule(text, "PERSON")
    assert "Quorinne and Vrennock" in _rule(text, "ORG")


# --------------------------------------------------------------------------------------------------------------
# L22: the other party roles and the "hereinafter" forms
# --------------------------------------------------------------------------------------------------------------

def test_l22_other_party_roles_and_hereinafter_forms():
    text = ("The appeal was lodged by Tavrek Olminsky (hereinafter \"the appellant\") against Mr Ilmar Vrennock "
            "(\"the Defendant\"). Ysanne Quorinne (hereinafter referred to as the intervener) was heard.\n")
    people = _rule(text, "PERSON")
    assert "Tavrek Olminsky" in people and "Ilmar Vrennock" in people and "Ysanne Quorinne" in people


def test_l22_a_body_name_with_a_number_or_a_small_letter_legal_form():
    text = ("The application was lodged by Kestrow 24 Medien (\"the applicant company\"). A second one was lodged "
            "by Druvenko Teknik d.o.o. (\"the second applicant company\").\n")
    orgs = [text[s:e] for s, e, k, r in enlp.rule_spans(text) if r == "applicant_body"]
    assert "Kestrow 24 Medien" in orgs and "Druvenko Teknik d.o.o." in orgs


def test_l22_control_a_public_body_or_a_state_as_a_party_is_no_person():
    text = ("The action was brought against the Council of the Ruritanian Union (\"the defendant\"), the Kingdom "
            "of Sweden (\"the intervener\") and the Home Department (\"the Respondent\"). Quellborne Kinetics Ltd "
            "(\"the Claimant\") replied.\n")
    assert [text[s:e] for s, e, k, r in enlp.rule_spans(text) if r == "applicant_name"] == []


def test_l22_control_the_applicant_in_brackets_is_still_read():
    text = "The application was lodged by a Ruritanian national, Tavrek Olminsky (\"the applicant\").\n"
    assert "Tavrek Olminsky" in _rule(text, "PERSON")


# --------------------------------------------------------------------------------------------------------------
# L23: the composition paragraph
# --------------------------------------------------------------------------------------------------------------

def test_l23_cue_in_capitals_blank_line_and_inline_form():
    text = ("THE COURT, SITTING AS A CHAMBER COMPOSED OF:\n\nTavrek Olminsky, President,\nYsanne Quorinne,\n"
            "Ilmar Vrennock, judges,\nand Zdenka Zeldane, Section Registrar,\n\nHaving deliberated in private,\n")
    people = _rule(text, "PERSON")
    assert {"Tavrek Olminsky", "Ysanne Quorinne", "Ilmar Vrennock", "Zdenka Zeldane"} <= set(people)
    text = ("The Court, sitting as a Chamber composed of Mr Tavrek Olminsky, President, Mrs Ysanne Quorinne, "
            "Mr Ilmar Vrennock, judges, and Mrs Zdenka Zeldane, Registrar, delivers this judgment.\n")
    people = [text[s:e] for s, e, k, r in enlp.rule_spans(text) if r == "composition"]
    assert {"Tavrek Olminsky", "Ysanne Quorinne", "Ilmar Vrennock", "Zdenka Zeldane"} <= set(people)


def test_l23_the_paragraph_ends_at_the_sentence_end_in_a_long_line():
    text = ("The Chamber was composed of: Tavrek Olminsky, President, Ysanne Quorinne, judges, and Ilmar Vrennock, "
            "Registrar. The Ruritanian Government, Agent Zoltanek, Deputy Agent, replied.\n")
    people = [text[s:e] for s, e, k, r in enlp.rule_spans(text) if r == "composition"]
    assert set(people) == {"Tavrek Olminsky", "Ysanne Quorinne", "Ilmar Vrennock"}


def test_l23_the_inline_form_ends_before_the_next_line_in_small_letters():
    text = ("THE COURT ( Fifth Chamber ) ,\ncomposed of B. Olminsky , President of the Chamber , V. Quorinne , Á. Domokesz ( Rapporteur ) and "
            "I. Vrennock , Judges ,\nAdvocate General : M. Zeldane ,\nRegistrar : P. Hrabovek , Administrator ,\n"
            "having regard to the written procedure and to Article 267 TFEU , Druvenko Teknik S.r.l. and Directive "
            "2014/24 ( OJ 2014 L 94 , p. 65 ) , gives the following\nJudgment\n")
    spans = [text[s:e] for s, e, k, r in enlp.rule_spans(text) if r == "composition"]
    assert {"B. Olminsky", "V. Quorinne", "I. Vrennock", "Á. Domokesz"} <= set(spans)
    assert not any("TFEU" in v or "OJ" in v or "Druvenko" in v or "Directive" in v for v in spans)
    out, _spans = _mask(text)
    assert "Article 267 TFEU" in out and "OJ 2014 L 94" in out and "S.r.l." in out


def test_l23_control_prose_after_composed_of_is_no_composition_paragraph():
    text = "The court martial was composed of Squadron Leader Brockwith and Flight Lieutenant Wingsby.\n"
    assert [r for s, e, k, r in enlp.rule_spans(text) if r == "composition"] == []


# --------------------------------------------------------------------------------------------------------------
# L27, M07, L37: companies of the member states
# --------------------------------------------------------------------------------------------------------------

def test_l27_a_small_letter_form_with_a_capital_first_letter():
    for form in ("Sp. z o.o.", "D.o.o.", "S.r.o.", "sp.j.", "Asbl"):
        text = "The action was brought by Druvenko Teknik " + form + " on 3 May 2031.\n"
        assert any(o.startswith("Druvenko Teknik") for o in _rule(text, "ORG")), form


def test_l27_control_initials_after_a_name_are_no_legal_form():
    text = "The witness Zdenka E.V. was heard on 3 May 2031.\n"
    assert _rule(text, "ORG") == []


def test_m07_a_form_before_a_hyphen_and_a_word_is_a_form():
    text = "The Ravenel Handel GmbH-owned plant was sold to Druvenko Teknik SA-NV in 2030.\n"
    orgs = _rule(text, "ORG")
    assert "Ravenel Handel" in orgs and "Druvenko Teknik" in orgs


def test_m07_control_a_form_glued_to_a_number_is_a_code():
    text = "See comments AG-07, AG-09 and Kommentar SE-12 of the review.\n"
    assert _rule(text, "ORG") == []


def test_l37_a_name_after_two_roles_and_a_number_inside_a_name():
    text = ("Applicant/Appellant Ravenel Handel GmbH lodged the appeal. Studio 54 Media GmbH intervened on "
            "9 October 2030.\n")
    orgs = _rule(text, "ORG")
    assert "Ravenel Handel" in orgs and "Studio 54 Media" in orgs


def test_l37_control_a_date_before_the_name_is_no_part_of_it():
    text = "On 9 October 2030 Ravenel Handel Oyj lodged the appeal.\n"
    orgs = _rule(text, "ORG")
    assert any(o.startswith("Ravenel Handel") for o in orgs) and not any("2030" in o or "October" in o for o in orgs)


# --------------------------------------------------------------------------------------------------------------
# L28: addresses of the member states after a cue
# --------------------------------------------------------------------------------------------------------------

def _cue_addresses(text: str):
    found: list = []
    enlp._eu_addresses(text, found)
    return [text[s:e] for s, e, _k, _r in found]


def test_l28_small_street_words_and_two_postcode_forms():
    text = "The company is established at viale Quorinne 12, 20121 Milano, Italy.\n"
    assert _cue_addresses(text) == ["viale Quorinne 12, 20121 Milano, Italy"]
    text = "It has its registered office at Rua Vrennock 12, 1000-205 Lisboa, Portugal.\n"
    assert _cue_addresses(text) == ["Rua Vrennock 12, 1000-205 Lisboa, Portugal"]
    text = "The applicant, residing at Teach Zeldane 4, Baile Quorinne, X99 F6T2, Ireland, replied.\n"
    assert _cue_addresses(text) == ["Teach Zeldane 4, Baile Quorinne, X99 F6T2, Ireland"]


def test_l28_the_country_ends_the_address():
    text = ("Druvenko Oy, with its registered office at Sorvakatu 7, 67100 Kokkola, Finland, Tavrek Olminsky, "
            "Ysanne Quorinne and others brought the action.\n")
    assert _cue_addresses(text) == ["Sorvakatu 7, 67100 Kokkola, Finland"]
    text = "It has its registered office at Sorvakatu 7, 22000 Brest, Belarus, and a branch in Lindau.\n"
    assert [text[s:e] for s, e in enlp.eu_address_spans(text)] == ["Sorvakatu 7, 22000 Brest, Belarus"]


def test_l28_control_us_and_uk_addresses_are_left_to_the_english_rules():
    text = ("The tenant, residing at 1408 Fernhill Loop NE, Port Hadlow, WA 99999, replied. The agent is based "
            "at 12 Ravenel Road, Brackenmoor ZZ1 9ZZ.\n")
    assert _cue_addresses(text) == []


# ==============================================================================================================
# Part B of the group "prose": L13, L16, L19, L21, L32, L33, L34, L38, L41, L42
# ==============================================================================================================

def _spans(text: str):
    return [(k, r, text[s:e]) for s, e, k, r in enlp.rule_spans(text)]


def _by_rule(text: str, rule: str):
    return [v for _k, r, v in _spans(text) if r == rule]


# --------------------------------------------------------------------------------------------------------------
# L13: a group of the abbreviation list that a courtesy title gave to a person
# --------------------------------------------------------------------------------------------------------------

def test_l13_an_abbreviation_group_that_a_title_gave_to_a_person_is_read_alone():
    text = "Mr J.D. arrived at noon. Later J.D. said that the door was open.\n"
    assert _by_rule(text, "context_initials").count("J.D") >= 2
    out, _spans_ = _mask(text)
    assert "J.D" not in out


def test_l13_control_the_degree_and_the_abbreviation_stay_readable():
    text = "Mr J.D. arrived at noon. Dr Evander Olvent, J.D., signed the letter. He holds a J.D. from the university.\n"
    out, _spans_ = _mask(text)
    assert ", J.D.," in out and "a J.D. from" in out
    # without a title nothing makes the group a person
    assert _rule("The U.S. said nothing. The M.D. is a degree of medicine.\n", "PERSON") == []


# --------------------------------------------------------------------------------------------------------------
# L16: "<Surname> AG" of an Advocate General; ", NV" after a town
# --------------------------------------------------------------------------------------------------------------

def test_l16_the_surname_of_an_advocate_general_is_no_company():
    for text, name in (
        ("Brannwick AG's Opinion was delivered on 3 May 2029.\n", "Brannwick"),
        ("As Dorrancourt AG observed in point 40 of his Opinion, the rule is clear.\n", "Dorrancourt"),
        ("In that case Advocate General Van Brannwick AG noted the point.\n", "Van Brannwick"),
        ("That follows from the Opinion of Tavrekson AG in that case.\n", "Tavrekson"),
    ):
        assert _rule(text, "ORG") == [], text
        assert _rule(text, "PERSON") == [name], text


def test_l16_the_code_of_a_state_after_a_town_is_no_legal_form():
    text = "The office is at 12 Sorrel Road, Hendervale, NV 99999. He lives in Marlowick, NV.\n"
    assert _rule(text, "ORG") == []


def test_l16_control_a_company_with_that_form_is_still_masked():
    text = ("The applicant, Kestrelwerk AG, brought an action. Kestrelwerk AG observed that the Opinion of the "
            "Advocate General was wrong.\n")
    assert _rule(text, "ORG").count("Kestrelwerk") == 2 and _rule(text, "PERSON") == []
    assert _rule("The defendant, Tulpenhaven, NV, is a company of Dutch law.\n", "ORG") == ["Tulpenhaven"]
    assert _rule("Tulpenhaven NV sold the goods.\n", "ORG") == ["Tulpenhaven"]


# --------------------------------------------------------------------------------------------------------------
# L19: the pronoun "I" and an ordinary noun after a rank word and a letter
# --------------------------------------------------------------------------------------------------------------

def test_l19_the_pronoun_and_a_class_of_things_after_a_rank_word_are_no_person():
    text = "As Judge I held that the claim failed. As Witness I saw the car.\n"
    assert _rule(text, "PERSON") == []
    out, _spans_ = _mask(text)
    assert "Judge I held" in out and "Witness I saw" in out
    text = "The company issued Private A Shares. The Major A Roads were closed.\n"
    assert _rule(text, "PERSON") == []
    out, _spans_ = _mask(text)
    assert "Private A Shares" in out and "Major A Roads" in out


def test_l19_control_a_letter_and_a_surname_after_a_rank_word_are_a_person():
    text = "Private A and Private B testified. Officer M Gralendar and Judge I Kessany were present.\n"
    people = _rule(text, "PERSON")
    assert "A" in people and "B" in people and "M Gralendar" in people and "I Kessany" in people
    # a surname that is also a dictionary word, after the two rank words that are also adjectives
    people = _rule("Major B Thorn came. Private A Lamb came. Private A Kessany testified.\n", "PERSON")
    assert people == ["B Thorn", "A Lamb", "A Kessany"]


# --------------------------------------------------------------------------------------------------------------
# L21: the sentence end right before the initial
# --------------------------------------------------------------------------------------------------------------

def test_l21_a_given_name_at_a_sentence_end_and_a_lettered_heading_are_two_things():
    text = "She met Ayla. B. The facts of the case are as follows.\n"
    assert _by_rule(text, "trailing_initial") == []
    out, _spans_ = _mask(text)
    assert ". B. The facts" in out


def test_l21_control_a_given_name_and_the_initial_of_the_surname():
    text = "Ms Zalvina B. and Evander Kh. were heard. Ayla B. stated that she left.\n"
    got = _by_rule(text, "trailing_initial")
    assert "Zalvina B" in got and "Evander Kh" in got and "Ayla B" in got


# --------------------------------------------------------------------------------------------------------------
# L38: a legal form with a full stop after a given name
# --------------------------------------------------------------------------------------------------------------

def test_l38_a_legal_form_after_a_given_name_is_no_initial():
    text = "Viktor Kft. sold the goods. Zdenka Zrt. bought them. Leander Lda. paid the price.\n"
    assert _rule(text, "PERSON") == []
    assert _rule(text, "ORG") == ["Viktor Kft.", "Zdenka Zrt.", "Leander Lda."]
    out, _spans_ = _mask(text)
    assert "Viktor" not in out and "Zdenka" not in out and "Leander" not in out


def test_l38_control_two_small_letters_that_are_no_form_are_an_initial():
    assert _by_rule("Evander Kh. was heard on the next day.\n", "trailing_initial") == ["Evander Kh"]


# --------------------------------------------------------------------------------------------------------------
# L41: a given name outside the lexicon before the initial of the surname
# --------------------------------------------------------------------------------------------------------------

def test_l41_a_given_name_outside_the_lexicon_before_a_trailing_initial():
    b = lc.bundle("en")
    for name in ("zalvina", "tavrek"):
        assert name not in b.all_first_names
    text = "Zalvina B. stated that she saw the car. Yesterday Tavrek K. said that he left.\n"
    assert _by_rule(text, "trailing_initial") == ["Zalvina B", "Tavrek K"]
    out, _spans_ = _mask(text)
    assert "Zalvina" not in out and "Tavrek" not in out and "Yesterday" in out
    # a person word before the pair is enough, also for the letter of a judge
    assert _by_rule("His cousin Tavrek J. lived there.\n", "trailing_initial") == ["Tavrek J"]


def test_l41_control_a_label_a_judge_and_a_citation_are_no_given_name():
    for text in (
        "The Olminsk B. route is closed.\n",          # a determiner before the pair
        "Vrennock J. stated the law in that case.\n",  # a surname and the mark of a judge
        "Vitamin D. was given to the child.\n",        # an English word
        "Fed. R. Civ. P. states the rule.\n",          # an abbreviation with its own full stop
        "The file was sent to Brzozow K. on 3 May.\n",  # no person place
    ):
        assert _by_rule(text, "trailing_initial") == [], text


# --------------------------------------------------------------------------------------------------------------
# L32: a nationality, a public body or a court in its own language after a person word
# --------------------------------------------------------------------------------------------------------------

def test_l32_a_public_body_after_a_person_word_is_no_person():
    for text in (
        "The prosecutor, Tribunale di Valdorsa, sent the file.\n",
        "The prosecutor, Landgericht Tavrekburg, sent the file.\n",
        "A witness, Monegasque Police, wrote to the court.\n",
        "The officer, Lubbock Regional Police, came at noon.\n",
        "The applicants, Kazakhstani Olminsk, left the country.\n",
    ):
        assert _by_rule(text, "apposition") == [], text


def test_l32_control_a_person_after_a_person_word_is_still_masked():
    text = ("A neighbour, Zdenka Petrović, saw it. His brother, Cyprian Vossler, came. A neighbour, Ayla House, "
            "called the police.\n")
    assert _by_rule(text, "apposition") == ["Zdenka Petrović", "Cyprian Vossler", "Ayla House"]


def test_l32_control_an_unknown_given_name_before_a_surname_that_is_a_public_word_is_masked():
    # repair of the fix: the given name needs no entry in the lexicon; a name of 3 words is read too
    b = lc.bundle("en")
    assert "zalvina" not in b.all_first_names and "tavrek" not in b.all_first_names
    text = "A witness, Zalvina House, called the police.\n"
    assert _by_rule(text, "apposition") == ["Zalvina House"]
    out, _spans_ = _mask(text)
    assert "Zalvina" not in out
    text = "The witness, Tavrek Olminsky House, said that he saw the car.\n"
    assert _by_rule(text, "apposition") == ["Tavrek Olminsky House"]
    out, _spans_ = _mask(text)
    assert "Tavrek" not in out and "Olminsky" not in out
    # a body named by an unknown town gets a code: masked, never readable in part
    assert _by_rule("The officer, Olminsk Police, came at noon.\n", "apposition") == ["Olminsk Police"]


def test_l32_only_the_first_word_must_have_the_shape_of_a_given_name():
    # second repair (independent check): the words after the first one are not tested, and a name of 4 words is read
    for text, name in (
        ("The witness, Zalvina Sedge House, said that she saw the car.\n", "Zalvina Sedge House"),
        ("A neighbour, Zalvina Ysanne Olminsky House, called the police.\n", "Zalvina Ysanne Olminsky House"),
    ):
        assert _by_rule(text, "apposition") == [name], text
        out, _spans_ = _mask(text)
        assert "Zalvina" not in out and "Sedge" not in out and "Olminsky" not in out, text
    # an unknown town before a public body: a PERSON code, so the body stays masked (the cost the check accepted)
    assert _by_rule("The officer, Olminsk District Police, came at noon.\n", "apposition") == [
        "Olminsk District Police"]


def test_l32_control_a_known_town_before_a_public_body_stays_readable():
    for text in ("The prosecutor, Lubbock Regional Court, sent the file.\n",
                 "The officer, Lubbock Police, came at noon.\n",
                 "The prosecutor, Court Olminsky, sent the file.\n"):
        assert _by_rule(text, "apposition") == [], text
    out, _spans_ = _mask("The prosecutor, Lubbock Regional Court, sent the file.\n")
    assert "Lubbock Regional Court" in out


# --------------------------------------------------------------------------------------------------------------
# L33: two lawyers are two persons, not one firm
# --------------------------------------------------------------------------------------------------------------

def test_l33_two_lawyers_after_represented_by_are_two_persons():
    text = "The applicant was represented by Ayla Kessany and Leander Vrennock, lawyers practising in Brackenmoor.\n"
    assert _rule(text, "ORG") == []
    assert _rule(text, "PERSON") == ["Ayla Kessany", "Leander Vrennock"]
    out, spans = _mask(text)
    assert "Kessany" not in out and "Vrennock" not in out
    assert not _values(spans, "ORG")


def test_l33_control_a_firm_named_by_surnames_is_one_body():
    text = "The others were represented by Kessany, Vrennock and Olminsky, solicitors in Brackenmoor.\n"
    assert _rule(text, "ORG") == ["Kessany, Vrennock and Olminsky"]
    text = "The applicant was represented by Vrennock and Olminsky, lawyers practising in Brackenmoor.\n"
    assert _rule(text, "ORG") == ["Vrennock and Olminsky"]


# --------------------------------------------------------------------------------------------------------------
# L34: the plural post-nominal of judges of appeal, a possessive and a group word before "family"
# --------------------------------------------------------------------------------------------------------------

def test_l34_the_post_nominal_of_judges_of_appeal_opens_the_rule():
    text = "The appeal was heard by Vrennock, Tavrekson and Olminsky JJA.\n"
    assert sorted(_by_rule(text, "judge_postnominal")) == ["Olminsky", "Tavrekson", "Vrennock"]
    out, _spans_ = _mask(text)
    assert "Olminsky" not in out and "Vrennock" not in out and "JJA" in out
    assert sorted(_by_rule("Later Harwick and Dorrance LJJ agreed.\n", "judge_postnominal")) == ["Dorrance", "Harwick"]


def test_l34_a_possessive_or_a_group_word_before_family_is_no_surname():
    text = ("The Minister's family left. The Claimant's household moved. The Yazidi family fled. The Pomak family "
            "stayed. The Bedouin family moved on.\n")
    assert _by_rule(text, "family_name") == []


def test_l34_control_the_surname_of_a_family_is_still_masked():
    text = "The Olminsky family stayed. The Vrennock's family came. The Court and Olminsky JJ agreed.\n"
    assert _by_rule(text, "family_name") == ["Olminsky", "Vrennock"]
    assert _by_rule(text, "judge_postnominal") == ["Olminsky"]  # "the Court and": a body, no judge


def test_l34_control_a_group_word_that_is_also_a_surname_is_masked_before_family():
    # repair of the fix: a word for a people that is also a frequent surname is a surname before "family"
    text = "The Zulu family lived in Lindau. The Berber family stayed. The Ashkenazi family left.\n"
    assert _by_rule(text, "family_name") == ["Zulu", "Berber", "Ashkenazi"]
    out, _spans_ = _mask(text)
    assert "Zulu" not in out and "Berber" not in out and "Ashkenazi" not in out
    for word in ("zulu", "berber", "ashkenazi", "ahmadi", "basque", "alevi", "hazara", "sephardi", "romani", "romany"):
        assert word not in enlp._GROUP_WORDS
    # before the plural the word names the group
    assert _by_rule("The Zulu families of the district were heard.\n", "family_name") == []


def test_l34_romany_is_a_surname_before_family():
    # second repair (independent check): one more group word that is also a surname ("Romani" is read by the
    # nationality test, as in 24b170b)
    text = "The Romany family lived in Lindau. The Romany brothers stayed.\n"
    assert _by_rule(text, "family_name") == ["Romany", "Romany"]
    out, _spans_ = _mask(text)
    assert "Romany" not in out


def test_l34_control_romany_before_families_names_the_group():
    assert _by_rule("The Romany families of the district were heard. The Yazidi family fled.\n", "family_name") == []


# --------------------------------------------------------------------------------------------------------------
# L42: the search back for the start of an address part is bounded
# --------------------------------------------------------------------------------------------------------------

def test_l42_the_search_back_is_bounded():
    assert 100 <= enlp._ADDR_PART_MAX <= 400
    # a country name after a long run without a comma or a line break: the part before it is not read as a whole
    calls = []

    class _Text(str):
        def rfind(self, sub, start=0, end=None):  # records the lower bound of each search back
            calls.append(start)
            return str.rfind(self, sub, start, len(self) if end is None else end)

    text = _Text("x" * 3000 + " the buyer is here, Finland\n")
    assert enlp.eu_address_spans(text) == []
    assert calls and min(calls) > 2000


def test_l42_control_an_address_before_its_country_is_still_read():
    text = "He has lived since 1999 at 41, avenue Halvick, L-2710 Vaudrange, Luxembourg.\n"
    assert "41, avenue Halvick, L-2710 Vaudrange, Luxembourg" in [text[s:e] for s, e in enlp.eu_address_spans(text)]
    text = "The seller is Velmarra Oy, Sorvakatu 7, 67100 Kokkola, Finland.\n"
    assert "Sorvakatu 7, 67100 Kokkola, Finland" in [text[s:e] for s, e in enlp.eu_address_spans(text)]
