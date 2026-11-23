"""0.4.5 round 2, group "precis": in Précis mode the model must not mask procedural role labels, words of court
names and rule citations (English text only). French text never changes.

A fake model stands in for the real one (no model in the test environment): it "finds" fixed surfaces wherever
they occur, the way the real model misreads them. Invented data only: every name, court seat and sentence below
is made up for these tests."""
from __future__ import annotations

import pytest

from ragbase_shield.engine import Masker, MemoryStore
from ragbase_shield.engine import en_model_legal as eml
from ragbase_shield.engine import ner as nr


class _Backend:
    """A fake model: fixed finds (surface, model label, score) wherever the surface occurs in a chunk."""

    name = "callable:r2precis"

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


def _masker(finds, store=None, locale="en"):
    st = store if store is not None else MemoryStore(locale=locale)
    if locale == "en":
        m = Masker(st, locale="en", language="en", use_ner=False)
    else:
        m = Masker(st, locale=locale, use_ner=False)
    m.use_ner = True  # the fake backend stands in for the model
    m._backend = _Backend(finds)
    m._backend_tried = True
    return m, st


# ---------------------------------------------------------------------------------------------------------------
# 1. role labels
# ---------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("surface", [
    "the Pursuers", "The Defenders", "THE DEFENDERS", "Respondents", "the Second Respondent", "1st Claimant",
    "the Defendants'", "the Claimant’s", "Joint Applicants", "the Part 20 Defendant", "Appellee", "Movant",
    "the Defenders and Counterclaimants", "Petitioner and Respondent", "Third Party", "the Interested Party",
    "Counter-Defendant", "cross-claimant", "the Reclaimers", "the Minuter", "the Noters", "Judgment Debtor",
    "the Intervener", "Notice Party", "Co-Defendants", "PLAINTIFFS", "the Complainer", "the Accused",
])
def test_role_labels_are_roles(surface):
    assert eml.role_label(surface)


@pytest.mark.parametrize("surface", [
    "Odran Pursglove", "Defender Holdings", "Claimant Services Ltd", "the Bank", "Respondent Brickworks Ltd",
    "Hollin Defenders FC", "Brackwater", "the Purchaser", "the Landlord", "le défendeur", "la Requérante",
])
def test_names_and_other_words_are_not_role_labels(surface):
    assert not eml.role_label(surface)


def test_model_role_label_is_not_masked_and_does_not_spread():
    text = ("1. The Pursuers are the landlords of the shop at the harbour. The Defenders are the tenants.\n"
            "2. Admitted that the Defenders have not paid the rent. Quoad ultra denied. The Pursuers' averments "
            "are denied. Signed by Morven Askaig for the Defenders.")
    finds = [("Pursuers", "company", 0.8), ("Defenders", "company", 0.8), ("Morven Askaig", "person", 0.95)]
    m, st = _masker(finds)
    r = m.mask(text)
    assert r.text.count("Pursuers") == 2 and r.text.count("Defenders") == 3, r.text
    assert "Morven Askaig" not in r.text
    assert st.get_by_norm("ORG", "defenders") is None
    # a second document of the same dossier keeps them clear too
    r2 = m.mask("Note: the Defenders lodged answers on Friday.")
    assert "the Defenders lodged" in r2.text


def test_round1_masked_the_role_label():
    m, _st = _masker([("Pursuers", "company", 0.8)])
    from ragbase_shield.engine import en_model_legal as mod
    keep = mod.filter_model_cands
    try:
        mod.filter_model_cands = lambda text, cands, spans: list(cands)
        r = m.mask("The Pursuers seek decree for payment. The Pursuers are owed rent by Talisk Ltd.")
    finally:
        mod.filter_model_cands = keep
    assert r.text.count("Pursuers") < 2, r.text  # the old path masked it: this test file checks the new filter


# ---------------------------------------------------------------------------------------------------------------
# 2. court names with a chamber or division, rule citations
# ---------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("cite", [
    "rule 3.4(2)(a) of the Civil Procedure Rules 1998", "CPR 36.17", "CPR r. 44.2", "r. 44.2", "rules 44.2 to 44.4",
    "PD 57AD", "Practice Direction 51Z", "Order 84 rule 21 of the Rules of the Superior Courts", "O. 19 r. 28",
    "RCS 58.3", "OCR 33.22", "FPR 9.15", "Fed. R. Civ. P. 12(b)(6)", "Tex. R. Civ. P. 190.3",
    "Fed. R. Evid. 702", "Rule 56 of the Federal Rules of Civil Procedure", "Ohio Rule of Civil Procedure 26",
    "Rules of Civil Procedure", "rule 21.1 of the Family Procedure Rules 2010",
])
def test_rule_citations_are_legal_spans(cite):
    text = "As provided by " + cite + ", the court may act."
    spans = eml.legal_spans(text)
    i = text.index(cite)
    assert any(s <= i and e >= i + len(cite) for s, e in spans), (cite, [text[s:e] for s, e in spans])


@pytest.mark.parametrize("court", [
    "First-tier Tribunal (Tax Chamber)", "Upper Tribunal (Lands Chamber)", "High Court (Chancery Division)",
    "First-tier Tribunal (Immigration and Asylum Chamber)", "Upper Tribunal (Tax and Chancery Chamber)",
    "First-tier Tribunal (Health, Education and Social Care Chamber)", "High Court (King's Bench Division)",
    "FIRST-TIER TRIBUNAL (PROPERTY CHAMBER)",
])
def test_court_with_chamber_is_a_legal_span(court):
    text = "The appeal goes to the " + court + " next month."
    i = text.index(court)
    assert any(s <= i + len(court) - 2 and e >= i + len(court) for s, e in eml.legal_spans(text)), court


@pytest.mark.parametrize("text", [
    "Order 12345 was shipped on 4 May.", "Purchase Order PO-7731 is open.", "The rules of the club apply.",
    "Part of the fence fell down.", "Section 5 of the lease applies.", "Our Rules Committee meets on Monday.",
])
def test_ordinary_text_has_no_legal_span(text):
    assert eml.legal_spans(text) == [], [text[s:e] for s, e in eml.legal_spans(text)]


def test_court_word_found_alone_is_not_masked_anywhere():
    text = ("I, Ione Brackley, Head of Family at our firm, will run the case before the Family Court sitting at "
            "Carlisle. Costs follow rule 28.3 of the Family Procedure Rules 2010.")
    m, st = _masker([("Family", "company", 0.8), ("Ione Brackley", "person", 0.95)])
    r = m.mask(text)
    assert r.text.count("Family") == 3, r.text
    assert "Ione Brackley" not in r.text


def test_chamber_word_of_the_model_stays_clear():
    text = "The reference was made to the First-tier Tribunal (Property Chamber) by Teilo Brackenhurst-Ode."
    m, _st = _masker([("Property Chamber", "company", 0.7), ("Chamber", "company", 0.7),
                      ("Teilo Brackenhurst-Ode", "person", 0.95)])
    r = m.mask(text)
    assert "(Property Chamber)" in r.text and "Teilo" not in r.text, r.text


def test_department_line_above_the_firm_name_is_not_part_of_the_name():
    text = ("Kind regards\n\nIone Brackley\nSenior Associate | Chancery\nWenlock Pardoe LLP\n"
            "Before the Chancery Division in Leeds.")
    m, st = _masker([("Chancery\nWenlock Pardoe LLP", "company", 0.8), ("Ione Brackley", "person", 0.95)])
    r = m.mask(text)
    assert "| Chancery\n" in r.text and "Wenlock" not in r.text, r.text
    assert "Chancery Division" in r.text, r.text


@pytest.mark.parametrize("line,name", [
    ("For the attention of Mr Osric Pellingham MRICS", "Osric Pellingham MRICS"),
    ("The report is signed by Selwyn Mardale, FRICS", "Selwyn Mardale, FRICS"),
    ("Counsel: Peregrine Oakhurst KC", "Peregrine Oakhurst KC"),
    ("Prepared by Rowena Dalgetty, CPA", "Rowena Dalgetty, CPA"),
])
def test_post_nominal_letters_stay_readable(line, name):
    m, _st = _masker([(name, "person", 0.9)])
    r = m.mask(line + ".\nThank you.")
    assert name.split()[0] not in r.text, r.text
    assert name.split()[-1] in r.text, r.text


@pytest.mark.parametrize("name", ["Xiu Ma", "Ode Ba", "Bram Ace", "Jiro Kc", "Uche Mba", "PAUL MBA", "YAW CPA",
                                  "Ngozi CPA"])
def test_short_surnames_are_not_post_nominals(name):
    assert eml.cut_post_nominals(name, 0, len(name)) == (0, len(name))


def test_model_find_over_a_rule_citation_is_dropped():
    text = "Under Tex. R. Civ. P. 190.3 the parties of Brannock Feedlots LLC must disclose within 30 days."
    m, _st = _masker([("Tex. R. Civ. P.", "company", 0.7), ("Brannock Feedlots LLC", "company", 0.95)])
    r = m.mask(text)
    assert "Tex. R. Civ. P. 190.3" in r.text and "Brannock" not in r.text, r.text


def test_model_entity_of_an_earlier_document_is_not_masked_inside_a_court_name():
    m, st = _masker([("Lindqvar", "company", 0.9)])
    r1 = m.mask("Lindqvar sent the invoice for the boiler on Monday.")
    assert "Lindqvar" not in r1.text
    # the same word inside a protected court name of another document stays clear; elsewhere it stays masked
    m._backend = _Backend([])
    r2 = m.mask("The claim is in the Lindqvar County Court. Lindqvar has not paid.")
    assert "Lindqvar County Court" in r2.text, r2.text
    assert "Lindqvar has" not in r2.text, r2.text


# ---------------------------------------------------------------------------------------------------------------
# 3. real names stay masked
# ---------------------------------------------------------------------------------------------------------------

def test_names_next_to_roles_and_courts_stay_masked():
    text = ("Between Halvard Penmore (the Claimant) and Quillon Brakes Ltd (the Defendant), in the County Court at "
            "Norwich. Mr Penmore relies on CPR 31.6.")
    m, _st = _masker([("Halvard Penmore", "person", 0.95), ("Quillon Brakes Ltd", "company", 0.95),
                      ("Claimant", "company", 0.6)])
    r = m.mask(text)
    assert "Halvard" not in r.text and "Quillon" not in r.text, r.text
    assert "(the Claimant)" in r.text and "CPR 31.6" in r.text


# ---------------------------------------------------------------------------------------------------------------
# 4. French text never changes
# ---------------------------------------------------------------------------------------------------------------

def test_french_text_is_unchanged_by_the_filter():
    text = ("Le Tribunal judiciaire de Rennes (chambre civile) a statué. Les Défendeurs, la société Brévalec SARL "
            "et M. Yannick Kerhuel, invoquent l'article 700 du Code de procédure civile.")
    finds = [("Défendeurs", "company", 0.8), ("Brévalec SARL", "company", 0.95), ("Yannick Kerhuel", "person", 0.95)]
    m, _st = _masker(finds, locale="fr")
    a = m.mask(text).text
    m0, _st0 = _masker(finds, locale="fr")
    m0._en_legal_spans = lambda t: (_ for _ in ()).throw(AssertionError("English filter ran on French text"))
    b = m0.mask(text).text
    assert a == b


# ---------------------------------------------------------------------------------------------------------------
# 5. after the review (B1, B2, S1 to S4, N1, N2): the forms of the public standards, in new wordings
# ---------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("surface", [
    # US appellate captions: the trial role and the appeal role joined by a hyphen
    "Plaintiff-Appellee", "DEFENDANT-APPELLEE", "Defendants-Appellants", "Petitioner-Appellant",
    "Respondent-Cross-Appellant", "Plaintiffs-Counter-Defendants", "Claimant-Respondent",
    # the parties of a counterclaim
    "Defendant-in-Counterclaim", "Plaintiff in Counterclaim", "the Respondent to the Counterclaim",
    "Counterclaim-Defendant", "Counterclaim Plaintiffs",
    # criminal cases, intervention, insolvency office-holders
    "Intervening Party", "the Intervening Parties", "the Prosecution", "Prosecutors", "the Procurator Fiscal",
    "the Defence", "Real Party in Interest", "the Joint Liquidators", "the Provisional Liquidator",
    "the Administrators", "the Official Receiver", "Trustee in Bankruptcy", "the Petitioning Creditor",
    "Office-holder", "the Supervisor", "the Nominee",
])
def test_role_labels_of_the_public_standards(surface):
    assert eml.role_label(surface), surface


@pytest.mark.parametrize("surface", [
    "Prosecution Services Ltd", "Defence Logistics plc", "Liquidator Partners LLP", "Ivo Appellee",
    "Plaintiff-Ward Holdings", "the Supervisor's car park", "Real Estate Party Ltd", "Counterclaim",
    "la Partie intervenante", "le Liquidateur",
])
def test_names_with_role_words_are_not_role_labels(surface):
    assert not eml.role_label(surface), surface


@pytest.mark.parametrize("cite", [
    "regulation 4 of the Agency Workers Regulations 2010", "regulations 3 to 5", "reg. 7", "Regs. 12",
    "regulation 2 of the Conduct of Employment Agencies and Employment Businesses Regulations 2003",
    "rule 2 of the Tribunal Procedure (First-tier Tribunal) (General Regulatory Chamber) Rules 2009",
    "F.R.C.P. 26(b)(1)", "CPLR 3212", "C.P.L.R. 5222(b)", "Act of Sederunt (Sheriff Court Rules) 2025",
    "Act of Adjournal (Criminal Procedure Rules) 1996", "FPR 2010 r 9.15", "CPR 1998 r 3.9", "Ord. 53",
    "Ord. 84 r. 21", "LR 56.1", "L.R. 7.1", "Order 14, rule 1 of the Rules of the Court of Judicature "
    "(Northern Ireland) 1980", "Rules of the Court of Session", "Rules of the Superior Courts",
    "Sup. Ct. R. 10", "Pa.R.A.P. 1925(b)", "Pa. R.C.P. No. 1035.2", "Fed.R.App.P. 4(a)(1)(A)",
])
def test_rule_citations_of_the_public_standards(cite):
    text = "As provided by " + cite + ", the court may act."
    i = text.index(cite)
    spans = eml.legal_spans(text)
    assert any(s <= i and e >= i + len(cite) for s, e in spans), (cite, [text[s:e] for s, e in spans])


@pytest.mark.parametrize("text", [
    "Order 1234 was shipped on 4 May.", "The LR form was sent.", "Reg 4 of the club.", "Act of God clauses apply.",
    "Rules of the house: no shoes.", "our regulations team meets weekly.", "F.R.C.P. is an acronym only.",
])
def test_more_ordinary_text_has_no_legal_span(text):
    assert eml.legal_spans(text) == [], [text[s:e] for s, e in eml.legal_spans(text)]


@pytest.mark.parametrize("surface", [
    "High Court", "King's Bench", "Queen's Bench Division", "Civil Division", "Criminal Division", "Outer House",
    "the Inner House", "Court of Claims", "Common Pleas", "Patents Court", "Companies", "Mercantile", "Youth Court",
    "Business and Property Courts", "Technology and Construction Court", "War Pensions and Armed Forces "
    "Compensation Chamber", "Health, Education and Social Care Chamber", "Financial List", "Competition List",
    "Court of Federal Claims", "Orphans' Court",
])
def test_words_of_court_names_of_the_standards(surface):
    assert eml.court_words_only(surface), surface


@pytest.mark.parametrize("surface", [
    "Health", "Business", "Common Ground", "Federal Express", "Outer Banks", "Land Rover", "Care Homes",
    "Mental Notes", "House", "Pensions", "Harbour House",
])
def test_ordinary_words_need_a_court_head(surface):
    assert not eml.court_words_only(surface), surface


@pytest.mark.parametrize("name,kept", [
    ("Rowan Stagg CBE", "Rowan Stagg"), ("Ilona Fairweather FRCR", "Ilona Fairweather"),
    ("Leofric Ashcombe, MRCVS", "Leofric Ashcombe"), ("Sir Torquil Ruthven KBE", "Sir Torquil Ruthven"),
    ("Magnus Ellery OBE DL", "Magnus Ellery"), ("Odile Pruett ACII", "Odile Pruett"),
    ("Anwen Corsley FCMA", "Anwen Corsley"), ("Cressida Holm FREng", "Cressida Holm"),
])
def test_honours_and_college_letters_are_cut(name, kept):
    s, e = eml.cut_post_nominals(name, 0, len(name))
    assert name[s:e] == kept


def test_post_nominal_cut_is_linear_on_long_runs():
    import time
    for body in (" " * 200000, "," * 200000, ", " * 100000):
        text = "Ann Odey" + body + "KC"
        t0 = time.perf_counter()
        eml.cut_post_nominals(text, 0, len(text))
        assert time.perf_counter() - t0 < 0.5


def test_model_finds_of_other_kinds_are_not_dropped_by_a_legal_span():
    text = "Under CPR 36.17 the offer stands."
    spans = eml.legal_spans(text)
    i = text.index("CPR")
    assert not eml.drop_model_find(text, i, i + 3, "ADDRESS", spans)
    assert eml.drop_model_find(text, i, i + 3, "ORG", spans)


def test_a_private_rule_book_keeps_its_owner_masked():
    text = "Part 3 of the Ferncliffe Rowing Club Regulations 2021 was breached by the member."
    spans = eml.legal_spans(text)
    i = text.index("Ferncliffe")
    j = text.index("Club") + len("Club")
    assert spans, spans
    assert not eml.drop_model_find(text, i, j, "ORG", spans)


# Repair of round 2 (review "law_french", B1): a barristers' set ("<court word> Chambers") and a trading name made
# of court words with no head word are private bodies. Invented names.
@pytest.mark.parametrize("surface", [
    "Chancery Lands Chambers", "Probate Chambers", "King's Bench Chambers", "Crown Circuit Chambers",
    "Commercial Chambers", "Property Chambers", "Civil Chambers", "Admiralty Chambers", "Employment Chambers",
    "Insolvency Chambers", "Supreme Lands", "Crown Property", "Family Tax", "Upper Crown", "Superior Planning",
])
def test_private_bodies_made_of_court_words_are_not_court_names(surface):
    assert not eml.court_words_only(surface), surface


@pytest.mark.parametrize("surface", [
    "Tax Chamber", "Lands Chamber", "Chancery Division", "Family", "Chancery", "Family Division", "Crown Court",
    "Upper Tribunal", "First-tier Tribunal", "Court of Session", "High Court of Justiciary", "County Court",
    "Insolvency and Companies List", "Property Chamber", "Immigration and Asylum Chamber", "Common Pleas",
    "Court of Claims", "Court of Judicature",
])
def test_court_parts_with_a_head_word_stay_court_names(surface):
    assert eml.court_words_only(surface), surface


# Repair of round 2 (review "law_french", S2): statutory instrument numbers and public bodies named with ordinary
# words are law in Precis too.
@pytest.mark.parametrize("cite", ["SI 2016/1024", "S.I. 1998/1833", "SSI 2020/5", "SR 2006/246", "WSI 2018/12",
                                  "S.I. No. 123 of 2019", "SR & O 1922/80"])
def test_statutory_instrument_numbers_are_read(cite):
    text = "See " + cite + " for the rule."
    assert [text[s:e] for s, e in eml.si_spans(text)] == [cite]


@pytest.mark.parametrize("text", ["Invoice 2016/1024 is due.", "SIM 2016/1024", "The ISI 2016/1024 file."])
def test_other_numbers_are_no_statutory_instrument(text):
    assert eml.si_spans(text) == []


@pytest.mark.parametrize("surface", [
    "Workplace Relations Commission", "Director of Public Prosecutions", "Personal Injuries Assessment Board",
    "Residential Tenancies Board", "Corporate Enforcement Authority", "Enforcement of Judgments Office",
    "Complex Commercial Litigation Division", "Scottish Ministers", "Data Protection Commission",
])
def test_public_bodies_named_with_ordinary_words(surface):
    assert eml.public_body_words(surface), surface


@pytest.mark.parametrize("surface", [
    "Brackenthwaite Housing Board", "Thistlewood Planning Office", "Hartsell Advisory Service",
    "Ottilie Commission", "Garroway Looms Board", "Board", "Residential Tenancies Trust", "Tenancy Services Ltd",
    "Crown Office Chambers", "Property Office Row", "Tax Office Chambers",
])
def test_private_bodies_stay_names(surface):
    assert not eml.public_body_words(surface), surface
