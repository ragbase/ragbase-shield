"""Round 3 review fixes of ``engine/merge.py`` (the guards of the finds of the English model set).

Items of HUB_REVIEW_TRIAGE.md: N03, N04, N06, N07, N10, N11, N12, N17, N18, N21, N22, N25, M06, M10, M13, M14.
Every name, firm, street, code and number here is invented (ZZ postcodes, 99999 ZIP codes, numbers in the 99 ranges).
Each test holds the case that the fix changes and controls that must still be masked.
"""
from __future__ import annotations

from ragbase_shield.engine import merge as mg

MERGE_KW = {"vote_one_word_min": 0.6, "sure_min": 0.9, "one_word_sure_min": 0.9}  # ner_en.MERGE_KW


def _find(text: str, needle: str, nth: int = 0) -> tuple[int, int]:
    i = -1
    for _ in range(nth + 1):
        i = text.index(needle, i + 1)
    return i, i + len(needle)


def _two(*spans):
    return {(a, b): frozenset({"knowledgator_base", "urchade_v3"}) for a, b, *_x in spans}


def _one(*spans):
    return {(a, b): frozenset({"urchade_v3"}) for a, b, *_x in spans}


def _run(text, spans, votes, rules=(), struct=()):
    return mg.merge_ner(text, spans, list(rules), list(struct), lang="en", en_set=True,
                        model_kinds=mg.EN_SET_KINDS, votes=votes, **MERGE_KW)


def _kept(text, spans, votes, rules=(), struct=()):
    return [text[m.start:m.end] for m in _run(text, spans, votes, rules, struct)]


def _spans(text, kind, label, score, *needles):
    return [(*_find(text, v), kind, label, score) for v in needles]


# ------------------------------------------------------------------ N03: a model phone number

def test_n03_a_date_a_sum_and_a_reference_are_no_phone_number():
    text = ("Signed on 2026-05-14 and on 14/05/2026 for 1,500,000 and for $ 2500000 and 3500000 EUR; see file "
            "AUD-CRM-2025-002299 and CN code 9999 70 10. Call 0161 496 0999 or +44 20 7946 0999.")
    bad = ("2026-05-14", "14/05/2026", "1,500,000", "2500000", "3500000", "AUD-CRM-2025-002299", "9999 70 10")
    good = ("0161 496 0999", "+44 20 7946 0999")
    spans = _spans(text, "PHONE", "urchade:phone number", 0.9, *bad, *good)
    assert _kept(text, spans, _two(*spans)) == list(good)
    # the path of the multilingual model is unchanged (PHONE is no kind of its own there, only the shape test)
    L = mg.lists_for("en")
    assert mg._value_ok("PHONE", "phone number", "1,500,000", text, _find(text, "1,500,000")[1], L)


# ------------------------------------------------------------------ N04: a model identity number

def test_n04_a_sum_with_its_currency_before_it_is_no_identity_number():
    text = ("The price was $ 150999 and EUR 250999 and £350999. Passport number 999000123 and card 450999. Her pay "
            "handle is $TovicOrwin99.")
    spans = _spans(text, "ID_CODE", "urchade:identity card number", 0.9, "150999", "250999", "350999", "999000123",
                   "450999", "TovicOrwin99")
    # a sign of money before a value that is no number is no sum (a payment handle)
    assert _kept(text, spans, _two(*spans)) == ["999000123", "450999", "TovicOrwin99"]


def test_n04_digits_alone_need_two_models_a_label_word_or_a_long_number():
    text = "There were 4521 pages in docket 778899. Tax number 4521 was given. Then 99900012 and Q-9990001 came."
    solo = _spans(text, "ID_CODE", "urchade:identity card number", 0.5, "4521", "778899")
    assert _kept(text, solo, _one(*solo)) == []          # one model, a short number, no label word
    assert _kept(text, solo, _two(*solo)) == ["4521", "778899"]   # two models
    cue = [(*_find(text, "4521", 1), "ID_CODE", "urchade:tax number", 0.5)]
    assert _kept(text, cue, _one(*cue)) == ["4521"]        # a label word before it
    long_ = _spans(text, "ID_CODE", "urchade:identity card number", 0.5, "99900012", "Q-9990001")
    assert _kept(text, long_, _one(*long_)) == ["99900012", "Q-9990001"]   # the shape of an identity number
    mixed = "Bring QX41-7720-55 with you."
    sp = _spans(mixed, "ID_CODE", "urchade:tax number", 0.5, "QX41-7720-55")
    assert _kept(mixed, sp, _one(*sp)) == ["QX41-7720-55"]  # letters and digits: unchanged


# ------------------------------------------------------------------ N21: a code of capitals

def test_n21_a_code_of_capitals_needs_two_models_or_a_label_word():
    text = "Write QZ9VTRWPLX down. Then QZXVTRWPLM. Member ID QZKVTRWPLB is hers."
    a = _spans(text, "ID_CODE", "knowledgator:id card number", 0.95, "QZ9VTRWPLX", "QZXVTRWPLM")
    assert _kept(text, a, _one(*a)) == []                 # one model alone, whatever its score
    assert _kept(text, a, _two(*a)) == ["QZ9VTRWPLX", "QZXVTRWPLM"]
    c = _spans(text, "ID_CODE", "knowledgator:id card number", 0.7, "QZKVTRWPLB")
    assert _kept(text, c, _one(*c)) == ["QZKVTRWPLB"]      # a label word before it
    word = "The word STRASBOURGISH and the word ELECTRICITY were typed."
    w = _spans(word, "ID_CODE", "knowledgator:id card number", 0.95, "ELECTRICITY")
    assert _kept(word, w, _two(*w)) == []                  # a word of English is never a code


# ------------------------------------------------------------------ N10: a postcode

def test_n10_a_short_code_or_a_plain_number_is_no_postcode_on_the_label_alone():
    text = ("Take road ZZ25 to the depot and fill form 99040 in, see paragraph 402. Post to ZZ9 9ZZ, to Z9Z 9Z9 or "
            "to 99999-0001. Postcode: ZZ22. Her ZIP is 99998. Dunbrook, CA 99997 is the town. We work in postcode "
            "areas such as ZZ23, in the ZZ26 area and in the district's 999001. Postal Code: ____ (e.g., Z8Z).")
    bad = ("ZZ25", "99040", "402")
    good = ("ZZ9 9ZZ", "Z9Z 9Z9", "99999-0001", "ZZ22", "99998", "99997", "ZZ23", "ZZ26", "999001", "Z8Z")
    spans = _spans(text, "ADDRESS", "knowledgator:location zip", 0.9, *bad, *good)
    assert _kept(text, spans, _two(*spans)) == list(good)


def test_n10_a_postcode_part_of_a_model_address_needs_the_marks_of_an_address():
    text = "Our office at 393 Quarvel Road, Dunbrook - ZIP 99422 is open. Take room 402 in building 120 then."
    a = _find(text, "393 Quarvel Road, Dunbrook - ZIP 99422")
    b = _find(text, "room 402 in building 120")
    spans = [(*a, "ADDRESS", "urchade:full address", 0.95), (*b, "ADDRESS", "urchade:full address", 0.95)]
    kept = _kept(text, spans, _two(*spans))
    assert "99422" in kept and any(k.startswith("393 Quarvel Road") for k in kept), kept
    assert "402" not in kept, kept
    # a list of outward codes is no list of postcodes without a postcode word
    t2 = "Zones Z1, Z2 and Z3 are closed. Postcodes: ZZ1 9ZZ, ZZ2 9ZZ."
    sp = [(*_find(t2, "Z1, Z2 and Z3"), "ADDRESS", "knowledgator:location zip", 0.99),
          (*_find(t2, "ZZ1 9ZZ, ZZ2 9ZZ"), "ADDRESS", "knowledgator:location zip", 0.99)]
    assert _kept(t2, sp, _two(*sp)) == ["ZZ1 9ZZ", "ZZ2 9ZZ"]


def test_n10_n11_a_short_code_or_a_number_next_to_another_address_find_is_a_part_of_it():
    text = ("The venue is 14 Bexlow Lane, Dunbrook - ZZ14. Her land is on 12 Quarvel Road at number 2399 there. "
            "The plan has number 2398 and code ZZ15.")
    spans = [(*_find(text, "14 Bexlow Lane, Dunbrook"), "ADDRESS", "urchade:full address", 0.95),
             (*_find(text, "ZZ14"), "ADDRESS", "knowledgator:location zip", 0.9),
             (*_find(text, "12 Quarvel Road"), "ADDRESS", "urchade:full address", 0.95),
             (*_find(text, "2399"), "ADDRESS", "knowledgator:location street", 0.9),
             (*_find(text, "2398"), "ADDRESS", "knowledgator:location street", 0.9),
             (*_find(text, "ZZ15"), "ADDRESS", "knowledgator:location zip", 0.9)]
    kept = _kept(text, spans, _two(*spans))
    assert "ZZ14" in kept and "2399" in kept, kept
    assert "2398" not in kept and "ZZ15" not in kept, kept   # no address next to them


# ------------------------------------------------------------------ N11: a bare number of an address

def test_n11_a_bare_number_is_an_address_only_after_a_building_or_street_word():
    text = ("Application no. 12399 was filed, clause number 14 applies, it took place in 2019 by way of 399 notes "
            "in court 12. Come to building number 1499 or to Quarvel Lane number 3499; house 2019 is closed.")
    bad = ("12399", "14", "399", "12")
    good = ("1499", "3499")
    spans = _spans(text, "ADDRESS", "knowledgator:location street", 0.95, *bad, *good)
    spans += [(*_find(text, "2019"), "ADDRESS", "knowledgator:location street", 0.95),
              (*_find(text, "2019", 1), "ADDRESS", "knowledgator:location street", 0.95)]   # a year, twice
    assert _kept(text, spans, _two(*spans)) == list(good)


# ------------------------------------------------------------------ N06: a company of ordinary words and two votes

def test_n06_two_votes_alone_do_not_make_a_company_of_ordinary_words():
    text = ("Human Rights matter here. Single Market rules apply. The contract with Bright Path Foods was renewed, "
            "and Open Harvest Kitchen's invoice came. Proofs came from Bulrush Print Works on Monday.")
    spans = _spans(text, "ORG", "urchade:organization", 0.9, "Human Rights", "Single Market", "Bright Path Foods",
                   "Open Harvest Kitchen", "Bulrush Print Works")
    kept = _kept(text, spans, _two(*spans))
    # a preposition before it or a possessive after it: the vote confirms these
    assert kept == ["Bright Path Foods", "Open Harvest Kitchen", "Bulrush Print Works"], kept
    assert _kept(text, spans, _one(*spans)) == []   # one model: none, as before
    # the rules, or a company word before the name, still confirm it without a vote
    t2 = "Our supplier Bright Path Foods wrote."
    sp = _spans(t2, "ORG", "urchade:organization", 0.9, "Bright Path Foods")
    assert _kept(t2, sp, _one(*sp)) == ["Bright Path Foods"]


# ------------------------------------------------------------------ N07: a rule name inside a sure model address

def test_n07_a_person_inside_a_sure_address_stays_with_the_rules_and_the_address_is_kept_around_it():
    text = "Write to 12 Quarry Wynd Road, Dunbrook, Mirrin Jorvale before Friday."
    a = _find(text, "12 Quarry Wynd Road, Dunbrook, Mirrin Jorvale")
    rules = [(*_find(text, "Mirrin Jorvale"), "PERSON")]
    out = [(text[m.start:m.end], m.kind, m.origin) for m in _run(text, [(*a, "ADDRESS", "urchade:full address", 0.99)],
                                                                  _two(a), rules)]
    assert out == [("12 Quarry Wynd Road, Dunbrook", "ADDRESS", "ner")], out   # no "supersede": the person stays
    # a person at the head of the address: the same
    t2 = "Send it to Ottilie Hall, 14 Quarvel Road, Dunbrook now."
    a2 = _find(t2, "Ottilie Hall, 14 Quarvel Road, Dunbrook")
    out2 = [(t2[m.start:m.end], m.kind, m.origin)
            for m in _run(t2, [(*a2, "ADDRESS", "urchade:full address", 0.99)], _two(a2),
                          [(*_find(t2, "Ottilie Hall"), "PERSON")])]
    assert out2 == [("14 Quarvel Road, Dunbrook", "ADDRESS", "ner")], out2


def test_n07_a_street_or_a_building_that_the_rules_read_as_a_name_is_still_replaced():
    text = "Bring it to Quarvel Road 224 tomorrow, then to Brackwell House, 9 Bexlow Lane, Dunbrook."
    a1 = _find(text, "Quarvel Road 224")
    a2 = _find(text, "Brackwell House, 9 Bexlow Lane, Dunbrook")
    rules = [(*_find(text, "Quarvel Road"), "ORG"), (*_find(text, "Brackwell House"), "ORG")]
    spans = [(*a1, "ADDRESS", "urchade:full address", 0.99), (*a2, "ADDRESS", "urchade:full address", 0.99)]
    out = [(text[m.start:m.end], m.kind, m.origin) for m in _run(text, spans, _two(*spans), rules)]
    assert ("Quarvel Road 224", "ADDRESS", "ner") in out and ("Quarvel Road", "ORG", "supersede") in out, out
    assert ("Brackwell House, 9 Bexlow Lane, Dunbrook", "ADDRESS", "ner") in out, out
    assert ("Brackwell House", "ORG", "supersede") in out, out


# ------------------------------------------------------------------ N12: a company named after its line of business

def test_n12_a_sector_word_with_a_company_cue_or_a_legal_form_is_a_company():
    text = ("Our supplier Harbour Logistics wrote, and the vendor Summit Energy agreed. Harbour Payroll Ltd paid. "
            "We joined Global Sales Team later; Harbour Ventures came too.")
    spans = _spans(text, "ORG", "urchade:organization", 0.9, "Harbour Logistics", "Summit Energy", "Harbour Payroll",
                   "Global Sales Team", "Harbour Ventures")
    kept = _kept(text, spans, _two(*spans))
    assert kept == ["Harbour Logistics", "Summit Energy", "Harbour Payroll"], kept
    # a unit of the writer stays readable also with a cue, and a sector name without any cue is left as before;
    # a practice group after the word for a person of the firm is no company
    sig = "Yours,\nOttilie Halvey\nPartner, Banking and Energy\nHead of Property Services"
    sp = _spans(sig, "ORG", "urchade:organization", 0.9, "Banking and Energy", "Property Services")
    assert _kept(sig, sp, _two(*sp)) == []


# ------------------------------------------------------------------ N22: general tests in place of one-form rules

def test_n22_job_titles_are_no_company():
    text = ("Ask the Regional VP of Sales or the Head of Legal Operations. The Chief Operating Officer and the Senior "
            "Account Manager agreed. Harbour Officer Supplies wrote.")
    spans = _spans(text, "ORG", "urchade:organization", 0.9, "Regional VP of Sales", "Head of Legal Operations",
                   "Chief Operating Officer", "Senior Account Manager")
    assert _kept(text, spans, _two(*spans)) == []
    L = mg.lists_for_set("en")
    words = ["Quarvelle", "Officer", "Supplies"]
    assert not mg._job_title(words, [w.lower() for w in words], " ".join(words), L)  # a coined word: a name


def test_n22_a_numbered_or_lettered_label_is_no_company():
    text = "The Series B closed, Phase 2 began and Class A shares were issued under Stage II. Kestrevale B replied."
    spans = _spans(text, "ORG", "urchade:organization", 0.9, "Series B", "Phase 2", "Class A", "Stage II",
                   "Kestrevale B")
    assert _kept(text, spans, _two(*spans)) == ["Kestrevale B"]   # a coined word before the letter: a name


def test_n22_a_list_of_parties_and_a_model_year():
    text = ("The claims of Zelwick, Tovic Hollow and the Estate of Welbrink were joined with Marrowfield or its "
            "Affiliates.")
    a = _find(text, "Zelwick, Tovic Hollow and the Estate of Welbrink")
    b = _find(text, "Marrowfield or its Affiliates")
    spans = [(*a, "ORG", "urchade:organization", 0.9), (*b, "ORG", "urchade:organization", 0.9)]
    assert _kept(text, spans, _two(*spans)) == []
    firm = "The firm Marrowfield, Welbrink and Halvey advised."
    f = _find(firm, "Marrowfield, Welbrink and Halvey")
    assert _kept(firm, [(*f, "ORG", "urchade:organization", 0.9)], _two(f)) == ["Marrowfield, Welbrink and Halvey"]
    year = "She drove a 2019 Quarvelle to the depot. In 2023 Kestrevale bought the site."
    sp = _spans(year, "ORG", "urchade:organization", 0.9, "Quarvelle", "Kestrevale")
    assert _kept(year, sp, _two(*sp)) == ["Kestrevale"]   # a year after a preposition is a date, the company stays


def test_n22_a_room_named_before_the_address_stays_readable_whatever_its_name():
    text = ("Meet in the Garden Room, 2199 Quarvel New Road, Dunbrook, or in the Upper Reading Suite, 14 Bexlow Lane, "
            "Dunbrook, or at Quarvel Hall, 9 Bexlow Lane, Dunbrook, or at Grand Hall, 12 Mirrin Lane, Dunbrook.")
    a = _find(text, "Garden Room, 2199 Quarvel New Road, Dunbrook")
    b = _find(text, "Upper Reading Suite, 14 Bexlow Lane, Dunbrook")
    c = _find(text, "Quarvel Hall, 9 Bexlow Lane, Dunbrook")
    d = _find(text, "Grand Hall, 12 Mirrin Lane, Dunbrook")
    spans = [(*x, "ADDRESS", "urchade:full address", 0.95) for x in (a, b, c, d)]
    kept = _kept(text, spans, _two(*spans))
    assert "2199 Quarvel New Road, Dunbrook" in kept and "14 Bexlow Lane, Dunbrook" in kept, kept
    assert "Quarvel Hall, 9 Bexlow Lane, Dunbrook" in kept, kept   # a named building is a part of the address
    # repair: "hall" also ends the name of a house, so a house of ordinary words is never cut off the address
    assert "Grand Hall, 12 Mirrin Lane, Dunbrook" in kept, kept


# ------------------------------------------------------------------ M06: an address typed in lower case

def test_m06_an_address_in_lower_case_is_kept_and_a_phrase_of_common_words_is_not():
    text = ("she lives at quarvel cottage, baker street, dunbrook now. Send it to her place of residence or to the "
            "family home. Deliver to the depot (Dunbrook) \"Quarvel Wharf\" side.")
    good = ("quarvel cottage, baker street, dunbrook",)
    bad = ("place of residence", "the family home")
    spans = _spans(text, "ADDRESS", "urchade:full address", 0.9, *good, *bad)
    assert _kept(text, spans, _two(*spans)) == list(good)
    L = mg.lists_for_set("en")
    assert not mg._common_words_address("(Dunbrook) \"Quarvel Wharf\"", L)   # capitals behind a bracket or a quote
    assert mg._common_words_address("place of residence", L) and mg._common_words_address("his home address", L)


# ------------------------------------------------------------------ M10: a rank and a given name

def test_m10_a_surname_that_is_also_a_rank_is_kept_after_a_title_and_offices_are_not_people():
    text = ("Mr Warden and Mrs Constable signed. The Warden and the Police Officer left; a Vice Admiral and the "
            "Commander stayed. Police came.")
    m = _spans(text, "PERSON", "urchade:person", 0.95, "Warden", "Constable")
    assert _kept(text, m, _two(*m)) == ["Warden", "Constable"]   # a surname after a title (was dropped as a rank)
    offices = [(*_find(text, "Warden", 1), "PERSON", "urchade:person", 0.95)]
    offices += _spans(text, "PERSON", "urchade:person", 0.95, "Police Officer", "Vice Admiral", "Commander")
    assert _kept(text, offices, _two(*offices)) == []            # offices named without the person
    assert mg._en_rank_phrase(["police", "officer"]) and mg._en_rank_phrase(["major", "general"])
    assert mg._en_rank_phrase(["lieutenant-governor"]) and mg._en_rank_phrase(["deputy", "chief", "constable"])
    assert not mg._en_rank_phrase(["police"]) and not mg._en_rank_phrase(["acting", "senior"])


# ------------------------------------------------------------------ M13: a role word before a name

def test_m13_a_lead_word_that_may_be_a_name_is_cut_only_inside_a_sentence():
    L = mg.lists_for_set("en")
    text = ("Imam Vetra Orwin spoke first. Later the Imam Vetra Orwin left with Chef Vetra Halvey. Chef Ottilie Halvey "
            "cooked.")
    a = _find(text, "Imam Vetra Orwin")
    b = _find(text, "Imam Vetra Orwin", 1)
    assert mg._cut_role_lead(text, *a, L) == a[0]                        # start of the text: the find stays whole
    assert text[mg._cut_role_lead(text, *b, L):b[1]] == "Vetra Orwin"    # after "the": a role
    c = _find(text, "Chef Vetra Halvey")
    d = _find(text, "Chef Ottilie Halvey")
    assert text[mg._cut_role_lead(text, *c, L):c[1]] == "Vetra Halvey"
    assert text[mg._cut_role_lead(text, *d, L):d[1]] == "Ottilie Halvey"    # an ordinary role noun: cut everywhere
    spans = [(*a, "PERSON", "knowledgator:name", 0.99), (*b, "PERSON", "knowledgator:name", 0.99)]
    assert _kept(text, spans, _two(*spans)) == ["Imam Vetra Orwin", "Vetra Orwin"]


# ------------------------------------------------------------------ M14: a stop word inside a sure name

def test_m14_a_joining_word_inside_a_sure_name_is_never_a_part_of_it():
    text = "Tovic And Ottilie Jorvale signed. Court Of Quarvelle sat. Tovic Orwin Be Jorvale spoke."
    bad = _spans(text, "PERSON", "knowledgator:name", 0.99, "Tovic And Ottilie Jorvale", "Court Of Quarvelle")
    assert _kept(text, bad, _two(*bad)) == []
    good = _spans(text, "PERSON", "knowledgator:name", 0.99, "Tovic Orwin Be Jorvale")
    assert _kept(text, good, _two(*good)) == ["Tovic Orwin Be Jorvale"]


# ------------------------------------------------------------------ N17: the label of a name field

def test_n17_a_bare_name_label_is_a_person_cue_only_at_a_field_start_or_after_a_person_word():
    def cue(text, needle):
        return mg._en_name_field_before(text, _find(text, needle)[0])

    assert not cue("Document Name: Quillara", "Quillara")
    assert not cue("File name = Quillara", "Quillara") and not cue("Court Name: Quillara", "Quillara")
    assert not cue("Username: Quillara", "Quillara") and not cue("User name: Quillara", "Quillara")
    assert cue("Name: Quillara", "Quillara") and cue("Form\n  Name = Quillara", "Quillara")
    assert cue("| Name: Quillara |", "Quillara") and cue("Client name: Quillara", "Quillara")
    assert cue("Applicant's Name: Quillara", "Quillara") and cue("First Name: Quillara", "Quillara")
    assert cue("Surname: Quillara", "Quillara") and cue("Your name: Quillara", "Quillara")
    text = "Registration\nDocument Name: Quillara\nName: Kestrev\n"
    spans = [(*_find(text, "Quillara"), "PERSON", "urchade:person", 0.7),
             (*_find(text, "Kestrev"), "PERSON", "urchade:person", 0.7)]
    assert _kept(text, spans, _one(*spans)) == ["Kestrev"]


# ------------------------------------------------------------------ N18: the connectors inside a model address

def test_n18_a_place_name_with_a_connector_is_not_split_and_a_lower_case_street_stays():
    text = "Deliver to 12 Quarvel Road, Dunbrook on Trent today, or to 14 Bexlow Lane in Orwin, or to 12 main street."
    a = _find(text, "12 Quarvel Road, Dunbrook on Trent")
    b = _find(text, "14 Bexlow Lane in Orwin")
    c = _find(text, "12 main street")
    spans = [(*a, "ADDRESS", "urchade:full address", 0.95), (*b, "ADDRESS", "urchade:full address", 0.95),
             (*c, "ADDRESS", "urchade:full address", 0.95)]
    kept = _kept(text, spans, _two(*spans))
    assert "12 Quarvel Road, Dunbrook on Trent" in kept, kept       # one find, the town whole
    assert "14 Bexlow Lane" in kept and not any(" in " in k for k in kept), kept   # a street, then a town: cut
    assert "12 main street" in kept, kept
    assert mg._piece_edges("at Quarvel Road office", 3, 22) == (3, 15)  # a word of the sentence is still cut


# ------------------------------------------------------------------ N25: the number before a model address

def test_n25_the_number_before_an_address_is_never_the_end_of_a_longer_number():
    text = "Ref 99887766554433221100 Quarvel Road, then 24 Bexlow Lane."
    a = _find(text, "Quarvel Road")
    assert mg._grow_address(text, *a)[0] == a[0]            # the long number is no house number
    b = _find(text, "Bexlow Lane")
    assert text[slice(*mg._grow_address(text, *b))] == "24 Bexlow Lane"
    t2 = "24 Bexlow Lane"
    assert mg._grow_address(t2, 3, len(t2)) == (0, len(t2))  # at the start of the text


# ====================================================================== repairs after the independent check

def _id(text, value, label="knowledgator:passport number"):
    sp = [(*_find(text, value), "ID_CODE", label, 0.9)]
    return _kept(text, sp, _one(*sp))


def test_repair_n04_a_short_number_after_the_word_of_an_identity_document_is_kept_from_one_model():
    for lead in ("Medical record", "Patient record", "Visa", "Residence permit:", "Work permit",
                 "Insurance certificate", "Certificate", "Birth certificate no", "Passport", "Driving licence",
                 "National identity card", "Social security", "Tax file", "Voter"):
        text = "She gave " + lead + " 7654399 to the clerk."
        assert _id(text, "7654399") == ["7654399"], lead
    # controls: no label word, one model: still no identity number; a sum and a year stay readable after the word
    assert _id("They counted 7654399 units in the store.", "7654399") == []
    assert _id("The insurance paid $ 7654399 last year.", "7654399") == []
    assert _id("The permit of 2019 was renewed.", "2019") == []
    # a word of capitals after a document word is no identity number from one model (a name of a system, a short
    # form); after a label word of an identifier it still is one
    assert _id("They share it through the driving licence network (QZXVTRWPLM) today.", "QZXVTRWPLM") == []
    assert _id("Her reference QZXVTRWPLM is on file.", "QZXVTRWPLM") == ["QZXVTRWPLM"]
    # the document words are a cue for ID_CODE only: an account or staff number keeps its own list
    text = "Her passport holds 765439 stamps."
    sp = [(*_find(text, "765439"), "ACCOUNT_NUMBER", "urchade:account number", 0.9)]
    assert _kept(text, sp, _one(*sp)) == []


def _org(text, name, votes=_two):
    sp = _spans(text, "ORG", "urchade:organization", 0.95, name)
    return _kept(text, sp, votes(*sp))


def test_repair_n22_a_short_form_at_the_head_of_a_company_name_is_no_job_title():
    L = mg.lists_for_set("en")
    assert _org("We hired MD Interiors for the fit-out.", "MD Interiors") == ["MD Interiors"]
    assert _org("We sued GC Bright Path last year.", "GC Bright Path") == ["GC Bright Path"]
    assert _org("The fee went from GM Global Trading.", "GM Global Trading") == ["GM Global Trading"]
    # a legal form after the find or at its end: a company, whatever its head
    assert _org("The shares of MD Holdings Ltd were sold.", "MD Holdings") == ["MD Holdings"]
    assert _org("The shares of VP Harbour Ltd were sold.", "VP Harbour") == ["VP Harbour"]
    words = ["GC", "Capital", "LLC"]
    assert not mg._job_title(words, [w.lower() for w in words], "GC Capital LLC", L)
    # a company that the rules or the dossier know is no job title
    words = ["CFO", "Direct"]
    assert mg._job_title(words, [w.lower() for w in words], "CFO Direct", L)
    assert not mg._job_title(words, [w.lower() for w in words], "CFO Direct", L, signals=(mg.SIGNAL_KNOWN,))
    assert not mg._job_title(words, [w.lower() for w in words], "CFO Direct", L, signals=(mg.SIGNAL_RULE,))
    # controls: the same short forms as an office stay readable
    for title in ("MD of Sales", "GC for Europe", "GM Operations", "Regional GM", "GC, Legal Affairs", "Deputy GC",
                  "Regional VP of Sales", "Group CFO"):
        text = "She became " + title + " in May."
        assert _org(text, title) == [], title


def _address_out(text, addr, rules):
    a = _find(text, addr)
    return [(text[m.start:m.end], m.kind, m.origin)
            for m in _run(text, [(*a, "ADDRESS", "urchade:full address", 0.95)], _two(a), rules)]


def test_repair_n07_no_part_of_a_sure_address_stays_readable_beside_a_rule_name():
    # the rules read the street as a person: the name stays with the rules, and the house number of one digit and
    # the town with no postcode are still masked
    text = "Write to 9 Tovic Mount, Dunbrook today."
    out = _address_out(text, "9 Tovic Mount, Dunbrook", [(*_find(text, "Tovic Mount"), "PERSON")])
    assert out == [("9", "ADDRESS", "ner"), ("Dunbrook", "ADDRESS", "ner")], out
    text = "Write to 12 Tovic Mount, Dunbrook on Sea today."
    out = _address_out(text, "12 Tovic Mount, Dunbrook on Sea", [(*_find(text, "Tovic Mount"), "PERSON")])
    assert out == [("12", "ADDRESS", "ner"), ("Dunbrook on Sea", "ADDRESS", "ner")], out
    # the rules read the street as a company right after the house number: the whole address is masked as one
    text = "Write to 7 Mirrin Bank, Dunbrook today."
    out = _address_out(text, "7 Mirrin Bank, Dunbrook", [(*_find(text, "Mirrin Bank"), "ORG")])
    assert ("7 Mirrin Bank, Dunbrook", "ADDRESS", "ner") in out and ("Mirrin Bank", "ORG", "supersede") in out, out
    # control: a person after the address keeps the entry of the rules (no "supersede"), a greeting is no town
    text = "Write to 12 Quarvel Road, Dunbrook, Mirrin Jorvale, Thanks."
    out = _address_out(text, "12 Quarvel Road, Dunbrook, Mirrin Jorvale, Thanks",
                       [(*_find(text, "Mirrin Jorvale"), "PERSON")])
    assert out == [("12 Quarvel Road, Dunbrook", "ADDRESS", "ner")], out


def test_repair_n17_family_and_party_words_before_a_bare_name_label():
    def cue(text, needle="Quillara"):
        return mg._en_name_field_before(text, _find(text, needle)[0])

    for lead in ("Mother's", "Father's", "Victim", "Deceased", "Debtor", "Creditor", "Guarantor", "Next of kin",
                 "Husband's", "Executor", "Physician"):
        assert cue("Form A " + lead + " Name: Quillara"), lead
    for lead in ("Document", "Court", "Product", "Scheme"):
        assert not cue("Form A " + lead + " Name: Quillara"), lead
    text = "Form A\nMother's Name: Quillara\nScheme Name: Kestrev\n"
    spans = [(*_find(text, "Quillara"), "PERSON", "urchade:person", 0.7),
             (*_find(text, "Kestrev"), "PERSON", "urchade:person", 0.7)]
    assert _kept(text, spans, _one(*spans)) == ["Quillara"]


def test_repair_n18_a_date_after_the_town_is_no_part_of_the_address():
    for tail, date in (("on Monday", "Monday"), ("in March", "March"), ("at Noon", "Noon"), ("on Fri", "Fri"),
                       ("and Tomorrow", "Tomorrow")):
        text = "Deliver to 12 Quarvel Road, Dunbrook " + tail + " please."
        a = _find(text, "12 Quarvel Road, Dunbrook " + tail)
        kept = _kept(text, [(*a, "ADDRESS", "urchade:full address", 0.95)], _two(a))
        assert kept == ["12 Quarvel Road, Dunbrook"], (tail, kept)
    # control: a place name with a join word is still one find
    text = "Deliver to 12 Quarvel Road, Dunbrook on Sea today."
    a = _find(text, "12 Quarvel Road, Dunbrook on Sea")
    assert _kept(text, [(*a, "ADDRESS", "urchade:full address", 0.95)], _two(a)) == ["12 Quarvel Road, Dunbrook on Sea"]


def test_repair_n10_the_neighbour_search_reads_only_the_finds_at_that_place():
    import random
    rnd = random.Random(7)
    text = "".join(rnd.choice("abcdefgh ,.;\n") for _ in range(4000))
    spans = sorted({(a, a + rnd.randint(1, 30)) for a in (rnd.randrange(0, 3960) for _ in range(300))})

    def slow(s, e):  # the definition
        for a, b in spans:
            if a < e and b > s:
                continue
            if 0 <= s - b <= 16 and not mg._SENTENCE_END_CHARS_RE.search(text, b, s):
                return True
            if 0 <= a - e <= 4 and not mg._SENTENCE_END_CHARS_RE.search(text, e, a):
                return True
        return False

    idx = mg._AddressIndex(text, spans)
    for _ in range(3000):
        s = rnd.randrange(0, 3990)
        e = s + rnd.randint(1, 10)
        assert idx.near(s, e) == slow(s, e), (s, e)
    # the question is asked only for a short code or a bare number: a whole address find never asks it
    calls = []
    t = "Send it to 12 Quarvel Road, Dunbrook ZZ1 9ZZ and to 14 Bexlow Lane, Dunbrook ZZ1 9ZY."
    sp = _spans(t, "ADDRESS", "urchade:full address", 0.95, "12 Quarvel Road, Dunbrook ZZ1 9ZZ",
                "14 Bexlow Lane, Dunbrook ZZ1 9ZY")
    real = mg._AddressIndex.near
    try:
        mg._AddressIndex.near = lambda self, s, e: calls.append((s, e)) or real(self, s, e)
        assert len(_kept(t, sp, _two(*sp))) == 2
    finally:
        mg._AddressIndex.near = real
    assert calls == []
