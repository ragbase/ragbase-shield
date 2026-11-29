"""Round 3, fixes of the code reviews, group "refs" (items L01, L02, L03, L04, L14, L15, L24, L25, L26, L30, L31 and
M12 of HUB_REVIEW_TRIAGE.md).

Files: ``engine/protect_refs_en.py``, ``engine/detectors_refs_en.py``, ``engine/locale.py`` (``legal_form``, the
party words of a citation) and ``engine/lexicon/en_legal_forms.txt``. English text only.

Invented people, firms and towns only. The treaties, the courts and the EU acts are real public law. Each test
named ``..._fix`` fails on the merged head 24b170b; each test named ``..._control`` holds what must still be
protected, read or masked after the fix (four controls also hold a new reading or a new name of the fix).

Repair of the fixes (the defects of the independent check): each test named ``..._repair`` fails on the first fix
(1903102); each test named ``..._repair_control`` holds what must still be protected or read after the repair.
"""
from __future__ import annotations

from ragbase_shield.engine import Masker, MemoryStore
from ragbase_shield.engine import detectors_refs_en as dr
from ragbase_shield.engine import locale as lc
from ragbase_shield.engine import protect_refs_en as pr


def _mask(text: str):
    m = Masker(MemoryStore(locale="en"), locale="en", use_ner=False)
    res = m.mask(text)
    return res.text, [(s.kind, text[s.start:s.end]) for s in res.spans]


def _protected(text: str) -> list[str]:
    return [text[s:e] for s, e in pr.legal_ref_spans_en(text, frozenset())]


def _numbers(text: str) -> list[str]:
    return [text[c.start:c.end] for c in dr.find_en_application_numbers(text)]


# ------------------------------------------------------------------------------------------------ L01: treaties

def test_l01_a_surname_before_a_treaty_word_is_not_protected_fix():
    # surnames that end like an adjective of place ("-ish", "-ian", "-i", "-an", "-ch"), a surname that is an
    # English word, and a surname that is also a town
    text = ("The Harrish Declaration, the Kovalian Charter, the Bellani Pact, the Tolman Covenant and the Brennich "
            "Protocol were filed. The Potter Declaration followed. See the Second Jackson Declaration.\n")
    kept = _protected(text)
    for name in ("Harrish", "Kovalian", "Bellani", "Tolman", "Brennich", "Potter", "Jackson"):
        assert not any(name in v for v in kept), (name, kept)


def test_l01_a_person_in_the_title_after_the_head_word_is_not_protected_fix():
    text = ("The Sworn Declaration of Delia Tully was filed with the Second Declaration of Hope Marsh and the "
            "Supplementary Declaration of Madison Hale.\n")
    kept = _protected(text)
    for name in ("Delia", "Tully", "Hope", "Marsh", "Madison", "Hale"):
        assert not any(name in v for v in kept), (name, kept)


def test_l01_the_declaration_of_a_witness_is_masked_fix():
    text = ("Mr Orvan Harrish gave evidence. The Harrish Declaration was filed on 3 May 2031, and the court read the "
            "Harrish Declaration again.\n")
    out, _ = _mask(text)
    assert "Harrish" not in out


def test_l01_a_word_after_a_courtesy_title_is_a_person_fix():
    # "Lincoln" is a town and a name: here the text itself makes it a person
    text = "Mr Lincoln signed first. The Lincoln Convention of the parties was then filed.\n"
    assert not any("Lincoln" in v for v in _protected(text))


def test_l01_treaties_stay_protected_control():
    text = ("The Paris Protocol of 23 October 1954 and the German Unification Treaty apply. The Vienna Convention, "
            "the European Social Charter, the North Atlantic Treaty, the Universal Declaration of Human Rights, the "
            "African Charter, the Lugano Convention, the Washington Treaty and the EU Charter apply too.\n")
    kept = " | ".join(_protected(text))
    for v in ("Paris Protocol", "German Unification Treaty", "Vienna Convention", "European Social Charter",
              "North Atlantic Treaty", "Universal Declaration of Human Rights", "African Charter",
              "Lugano Convention", "Washington Treaty", "EU Charter"):
        assert v in kept, v
    out, spans = _mask(text)
    assert out == text and not spans


# ---------------------------------------------------------------------------- L02: the court that refers a question

def test_l02_a_family_or_a_company_before_a_court_in_brackets_is_not_protected_fix():
    text = ("The request came from the Brennick Holdings family trust ( Regional Court ) and from the Tully Marsh "
            "Group ( the Commercial Court , Ruritania ) and from the Corte Brunetti firm of the applicant ( Court of "
            "Appeal ) .\n")
    kept = _protected(text)
    for name in ("Brennick", "Tully", "Marsh", "Brunetti"):
        assert not any(name in v for v in kept), (name, kept)


def test_l02_a_referring_court_in_its_own_language_stays_protected_control():
    text = ("REQUEST for a preliminary ruling from the Consiglio di Stato ( Council of State , Italy ) , from the "
            "Tribunal da Relação do Porto ( Court of Appeal , Porto , Portugal ) , from the Sąd Okręgowy w Warszawie "
            "( Regional Court , Warsaw , Poland ) and from the Bundesgerichtshof ( Federal Court of Justice , "
            "Germany ) .\n")
    kept = _protected(text)
    for v in ("Consiglio di Stato ( Council of State , Italy )",
              "Tribunal da Relação do Porto ( Court of Appeal , Porto , Portugal )",
              "Sąd Okręgowy w Warszawie ( Regional Court , Warsaw , Poland )",
              "Bundesgerichtshof ( Federal Court of Justice , Germany )"):
        assert v in kept, (v, kept)


# ------------------------------------------------------------------------ L03: court words of the national languages

def test_l03_a_surname_that_holds_a_court_word_is_not_protected_fix():
    # "hof", "sud", "rett", "rada" and "cour" are inside these invented surnames
    text = ("In the Hofmann judgment ( Supreme Court ) the claim failed, and the Sudworth case ( Court of Appeal ) "
            "followed it. The Supreme Court (Mr Hofmann) sat with the Court of Appeal (Barrett LJ), the District "
            "Court (Judge Radanovic) and the High Court (Ms Courtenay). The Hofmann judgment was final.\n")
    kept = _protected(text)
    for name in ("Hofmann", "Sudworth", "Barrett", "Radanovic", "Courtenay"):
        assert not any(name in v for v in kept), (name, kept)


def test_l03_a_person_named_like_a_court_word_is_not_protected_fix():
    # the word alone is a court word; the title, the letters of a judge or the English noun make it a person
    text = ("The Supreme Court (Mr Hof) and the Court of Appeal (Raad J) agreed. In the Rada judgment ( Supreme "
            "Court ) the appeal failed. The High Court (Delia Corte) sat.\n")
    kept = _protected(text)
    for name in ("Hof", "Raad", "Rada", "Corte"):
        assert not any(name in v for v in kept), (name, kept)


def test_l03_the_surname_is_masked_fix():
    text = ("Mr Aldo Hofmann appealed. In the Hofmann judgment ( Supreme Court ) the claim failed; the Hofmann "
            "judgment was final.\n")
    out, _ = _mask(text)
    assert "Hofmann" not in out


def test_l03_national_courts_stay_protected_control():
    text = ("The Regional Court (Sąd Okręgowy) and the Court of Cassation (Yargıtay) ruled; the Supreme Court "
            "(Høyesterett), the Court of Cassation (Cour de cassation), the Supreme Court (Hoge Raad), the Court of "
            "Appeal (Svea hovrätt) and the Supreme Court (Riigikohus) followed. An appeal lies before the Kúria ( "
            "Supreme Court , Hungary ) . The Kúria asks whether . The Amtsgericht Lindwerder ( Local Court , "
            "Lindwerder ) decided ; the Amtsgericht Lindwerder stayed the proceedings . The Szolnoki Törvényszék "
            "Cégbírósága ( Company Registration Court , Hungary ) agreed .\n")
    kept = _protected(text)
    for v in ("Sąd Okręgowy", "Yargıtay", "Høyesterett", "Cour de cassation", "Hoge Raad", "Svea hovrätt",
              "Riigikohus", "Szolnoki Törvényszék Cégbírósága ( Company Registration Court , Hungary )"):
        assert v in kept, (v, kept)
    assert kept.count("Kúria") == 2 and kept.count("Amtsgericht Lindwerder") == 2


# ------------------------------------------------------------------------------------------- L04: legal forms

def test_l04_a_name_written_like_a_capitals_only_form_is_a_name_word_fix():
    b = lc.bundle("en")
    for w in ("Ike", "Sia", "Oe", "Uab", "Ead", "Ood", "Ohg"):
        assert lc.legal_form(w, b) is None, w
        assert lc.is_name_word(w, b), w
        assert lc.is_name_word(w, b, kind="ORG"), w
        assert w.lower() not in b.legal_forms and w.lower() not in b.excluded, w
    assert "ike" in b.first_names  # a strong first name again, as before the new forms


def test_l04_people_named_ike_and_sia_are_masked_fix():
    text = "Ike Varnholt wrote to the court. Sia Quellbrook answered for the tenant.\n"
    out, spans = _mask(text)
    people = {v for k, v in spans if k == "PERSON"}
    assert "Ike Varnholt" in people and "Sia Quellbrook" in people
    assert "Ike" not in out and "Sia" not in out


def test_l04_the_forms_in_capitals_or_with_full_stops_are_forms_control():
    b = lc.bundle("en")
    for w in ("IKE", "SIA", "OE", "O.E.", "UAB", "EAD", "OOD", "OHG"):
        assert lc.legal_form(w, b) == "weak", w
        assert not lc.is_name_word(w, b) and not lc.is_name_word(w, b, kind="ORG"), w
    # the other forms keep their rule
    assert lc.legal_form("Ltd", b) == "strong" and lc.legal_form("Kft.", b) == "strong"
    assert lc.legal_form("Company", b) == "weak" and lc.legal_form("SA", b) == "weak" and lc.legal_form("Sa", b) is None
    assert not lc.is_name_word("Co", b, kind="ORG") and not lc.is_name_word("Company", b, kind="ORG")
    assert lc.bundle("fr").legal_forms_caps == frozenset()


def test_l04_a_company_with_a_form_in_capitals_is_masked_control():
    text = "The buyer is Brightwater Trading IKE. The seller is Quellon Foods SIA.\n"
    _, spans = _mask(text)
    orgs = " | ".join(v for k, v in spans if k == "ORG")
    assert "Brightwater Trading" in orgs and "Quellon Foods" in orgs


# --------------------------------------------------------------------- L14, L15: citations of the Court's case-law

class _Recorder:
    """Stands in for a compiled pattern and records where each scan starts."""

    def __init__(self, rx):
        self.rx = rx
        self.calls: list[tuple[int, int]] = []

    def finditer(self, text, pos, endpos):
        self.calls.append((pos, endpos))
        return self.rx.finditer(text, pos, endpos)


def test_l14_the_scan_before_a_citation_is_bounded_on_a_text_of_one_line_fix(monkeypatch):
    cite = "see Tully and Others v. Ruritania [GC], no. 1234/56, § 45; "
    text = "The Court recalls its settled case-law on this point and " * 40 + cite * 30  # one line, no line break
    rec = _Recorder(pr._ECHR_PARTY_TOK_RE)
    monkeypatch.setattr(pr, "_ECHR_PARTY_TOK_RE", rec)
    kept = _protected(text)
    assert kept.count("Tully and Others v. Ruritania [GC], no. 1234/56") == 30
    assert rec.calls and all(end - pos <= 160 for pos, end in rec.calls), max(e - p for p, e in rec.calls)


def test_l14_a_citation_at_the_start_of_a_line_and_after_a_long_line_control():
    text = ("Tully and Others v. Ruritania [GC], no. 1234/56, § 45\n" + "x" * 300 + " and the Court, in Marsh v. "
            "Ruritania (dec.), no. 22/33, held so.\n")
    kept = _protected(text)
    assert "Tully and Others v. Ruritania [GC], no. 1234/56" in kept
    assert "Marsh v. Ruritania (dec.), no. 22/33" in kept


def test_l15_a_connector_with_a_no_break_space_before_the_party_fix():
    text = "The Court refers to Tully v. Ruritania, no. 11/22, § 3, and Marsh v. Ruritania (dec.), no. 22/33.\n"
    kept = _protected(text)
    assert "Marsh v. Ruritania (dec.), no. 22/33" in kept
    text = "See & Marsh v. Ruritania (dec.), no. 22/33.\n"
    assert "Marsh v. Ruritania (dec.), no. 22/33" in _protected(text)


def test_l15_a_connector_with_a_plain_space_control():
    text = "The Court refers to Tully v. Ruritania, no. 11/22, § 3, and Marsh and Others v. Ruritania (dec.), no. 22/33.\n"
    kept = _protected(text)
    assert "Marsh and Others v. Ruritania (dec.), no. 22/33" in kept


# --------------------------------------------------------------------------- L24, L25, L26: application numbers

def test_l24_the_cue_without_a_full_stop_and_in_capitals_fix():
    assert _numbers("Application No 12345/06 was lodged by her husband.\n") == ["12345/06"]
    assert _numbers("APPLICATION NO. 22222/07\n") == ["22222/07"]
    assert _numbers("THE CASE ORIGINATED IN AN APPLICATION (NO. 33333/08) AGAINST RURITANIA.\n") == ["33333/08"]
    assert _numbers("The applications nos 44444/09 and 55555/09 were joined.\n") == ["44444/09", "55555/09"]


def test_l24_a_list_goes_on_after_a_line_break_fix():
    text = "The Court joined the applications (nos. 11111/00, 22222/00,\n33333/01 and\n44444/02).\n"
    assert _numbers(text) == ["11111/00", "22222/00", "33333/01", "44444/02"]


def test_l24_the_number_is_masked_end_to_end_control():
    text = "Application No 12345/06 was lodged by Mr Orvan Telk. The file 12345/06 was then joined.\n"
    out, spans = _mask(text)
    assert "12345/06" not in out and ("CASE_REF", "12345/06") in spans


def test_l24_what_is_no_application_number_control():
    assert _numbers("The planning application no 22/01234/FUL and application number 7 were refused.\n") == []
    assert _numbers("The application of 12/06 was late. Applications are numbered.\n") == []
    assert _numbers("The case originated in an application (no. 12121/30) against Ruritania.\n") == ["12121/30"]


def test_l25_the_rows_of_the_appended_table_fix():
    text = ("APPENDIX\nNo.\tApplication no.\tLodged on\tApplicant\n1.\t12345/06\t01/02/2006\tDelia Tully\n"
            "2.\t23456/06\t03/04/2006\tOrvan Telk\n\nNo. | Application No | Date\n1 | 34567/07 | 05/06/2007\n")
    assert _numbers(text) == ["12345/06", "23456/06", "34567/07"]
    # one cell per line
    text = "Application no.\n45678/08\nLodged on\n01/02/2008\nApplicant\nDelia Tully\n56789/08\n02/03/2008\n"
    assert _numbers(text) == ["45678/08", "56789/08"]


def test_l25_the_table_ends_and_dates_are_no_numbers_control():
    filler = "".join("The Court examined the complaint under Article %d.\n" % n for n in range(1, 21))
    text = "Application no.\tLodged on\n45678/08\t01/02/2008\n" + filler + "11/22 is the reference of the letter.\n"
    assert _numbers(text) == ["45678/08"]  # no date, and no number after twenty lines of prose
    assert _numbers("The application number is set out below.\n" + filler) == []


def test_l26_a_case_name_after_the_number_is_a_citation_fix():
    text = ("The Court held so (see application no. 55555/08, Tully and Others v. Ruritania, decision of 3 May "
            "2031).\n")
    assert _numbers(text) == []


def test_l26_the_file_of_a_party_is_still_read_control():
    text = ("Application no. 66666/09 was lodged by her husband, and application no. 77777/10, lodged by her son, "
            "was joined. See Marsh v. Ruritania (application no. 88888/11).\n")
    assert _numbers(text) == ["66666/09", "77777/10"]


# ------------------------------------------------------------------------------------- L30, L31: EU references

def test_l30_a_name_starts_with_a_capital_fix():
    assert "č".isupper() is False and "ž" not in pr._UC and "č" not in pr._UC and "Č" in pr._UC and "Ž" in pr._UC
    assert pr._MUNICIPALITY_RE.search("Obec čierna voda") is None
    text = "The claim came from the čierna Tribunal list ( Regional Court ) .\n"
    assert _protected(text) == []


def test_l30_names_with_capitals_outside_a_to_z_control():
    assert pr._MUNICIPALITY_RE.search("Obec Čierna Voda").group() == "Obec Čierna Voda"
    text = ("The requests came from the Ústavný súd ( Constitutional Court , Slovakia ) and from the Šiaulių "
            "apygardos teismas ( Regional Court , Šiauliai , Lithuania ) .\n")
    kept = _protected(text)
    assert "Ústavný súd ( Constitutional Court , Slovakia )" in kept
    assert "Šiaulių apygardos teismas ( Regional Court , Šiauliai , Lithuania )" in kept


def test_l31_a_celex_number_without_its_gate_word_fix():
    text = "In EU law, see 32016R0679 and 62018CJ0311.\n"
    kept = _protected(text)
    assert "32016R0679" in kept and "62018CJ0311" in kept


def test_l31_an_act_with_two_bases_fix():
    text = "Regulation (EU, Euratom) 2018/1046 and Decision ( EU , Euratom ) 2020/2053 apply.\n"
    kept = _protected(text)
    assert "Regulation (EU, Euratom) 2018/1046" in kept and "Decision ( EU , Euratom ) 2020/2053" in kept


def test_l31_keys_with_a_no_break_space_fix():
    text = ("DG MOVE replied, see OJ L 46. The Court of Justice of the European Union (CJEU) "
            "ruled.\n")
    kept = _protected(text)
    assert "DG MOVE" in kept and "OJ L 46" in kept and "CJEU" in kept


def test_l31_a_code_that_is_no_celex_number_control():
    # no text of the Union, or no year in the code: not a CELEX number, so an identifier rule may mask it
    assert _protected("Our reference is 32016R0679.\n") == []
    assert "38216R0679" not in _protected("In EU law, see file 38216R0679.\n")
    kept = _protected("See CELEX 32016R0679 and Regulation ( EC ) No 261/2004 and ECLI:EU:C:2026:812.\n")
    assert "CELEX 32016R0679" in kept and "Regulation ( EC ) No 261/2004" in kept and "ECLI:EU:C:2026:812" in kept


# -------------------------------------------------------------------------------- M12: "upon" in a case name

def _cited(text: str) -> list[str]:
    return [text[s:e] for s, e in lc._citation_spans(text, lc.bundle("en"))]


def test_m12_upon_before_a_party_is_a_word_of_the_sentence_fix():
    text = "The order was served by Delia Marsh upon Tully v Harlow Brickworks Ltd [1998] 1 WLR 5 last week.\n"
    kept = _cited(text)
    assert kept and not any("Delia" in v or "Marsh" in v for v in kept), kept


def test_m12_the_person_before_upon_is_masked_fix():
    text = "The order was served by Delia Marsh upon Tully v Harlow Brickworks Ltd [1998] 1 WLR 5 last week.\n"
    out, spans = _mask(text)
    assert "Delia Marsh" in {v for k, v in spans if k == "PERSON"}
    assert "Tully v Harlow Brickworks Ltd [1998] 1 WLR 5" in out


def test_m12_upon_in_the_name_of_a_town_control():
    # repair: the town of a real "upon" name (a public place), no longer any capital word before "upon"
    text = "See R v Newcastle upon Tyne Justices, ex parte Harlow [1998] RA 97.\n"
    assert "R v Newcastle upon Tyne Justices, ex parte Harlow" in _cited(text)
    out, spans = _mask(text)
    assert out == text and not spans


# ====================================================================================== repair of the fixes

# ------------------------------------------------------------------------- L31-gate: a client code is no CELEX

def test_l31_a_client_code_in_a_text_with_eur_and_a_year_repair():
    for text in ("Invoice total EUR 1,200 due 3 May 2024. Customer reference 12023AB0045.\n",
                 "The EUR 4,000 payment for 2025 has the bank reference 62018CJ0311.\n",
                 "In NEUTRAL terms the DEUTSCHE account of 2020 has the code 32019L0012.\n"):
        assert _protected(text) == [], text
        out, spans = _mask(text)
        assert any(k == "CASE_REF" for k, v in spans) or "32019L0012" in text, (out, spans)


def test_l31_a_code_after_an_identifier_word_or_with_no_celex_type_repair():
    # the text names EU law, and the codes are still the numbers of a person or of a matter
    text = ("Under EU law and Regulation (EU) 2016/679 the policy number 32019L0012, the file number 62018CJ0311, "
            "invoice no. 32016R0679, client ref: 32004R0261, and the codes 12021XY9876 and 32019PL0012 were noted.\n")
    kept = _protected(text)
    for code in ("32019L0012", "62018CJ0311", "32016R0679", "32004R0261", "12021XY9876", "32019PL0012"):
        assert not any(code in v for v in kept), (code, kept)


def test_l31_the_letters_eu_inside_a_word_are_no_sign_repair():
    for word in ("EUR", "NEUTRAL", "DEUTSCHE", "EUROPA", "MUSEUM"):
        assert _protected(f"The {word} note of 2020 names 62018CJ0311 twice.\n") == [], word


def test_l31_celex_numbers_of_eu_law_stay_protected_repair_control():
    kept = _protected("In EU law, see 32016R0679 and 62018CJ0311 (TFEU). EUR-Lex lists 52020PC0842.\n")
    assert "32016R0679" in kept and "62018CJ0311" in kept and "52020PC0842" in kept
    kept = _protected("The Official Journal published 32004R0261.\n")
    assert "32004R0261" in kept
    kept = _protected("See Directive (EU) 2019/1937 (32019L1937).\n")
    assert "32019L1937" in kept
    # the word "CELEX" names the number, whatever stands before
    kept = _protected("Reference: CELEX number 32016R0679.\n")
    assert "CELEX number 32016R0679" in kept


# ------------------------------------------------- L03-person: a surname that is, or ends like, a court word

def test_l03_a_first_name_before_a_court_word_with_a_capital_repair():
    text = "In the case of the Anna Gerecht ( Supreme Court ) the claim failed. Anna Gerecht appealed.\n"
    assert not any("Gerecht" in v for v in _protected(text))
    out, spans = _mask(text)
    assert "Gerecht" not in out and "Anna" not in out, out
    # an initial before the court word
    text = "The file of the D. Tiesa ( High Court ) was closed.\n"
    assert not any("Tiesa" in v for v in _protected(text))


def test_l03_a_court_word_that_the_text_writes_as_a_surname_repair():
    for text in ("Ms Delia Rada appealed. The Supreme Court (Rada) dismissed it.\n",
                 "Mr Hof appealed. The Court of Appeal (Hof) dismissed it.\n",
                 "Tomas Corte gave evidence. The Supreme Court (Corte) heard him.\n",
                 "Judge Raad sat. The Supreme Court (Raad) agreed.\n",
                 "D. Curia signed. The request came from the Curia ( Supreme Court , Ruritania ) file.\n"):
        assert _protected(text) == [] or not any(w in v for v in _protected(text)
                                                 for w in ("Rada", "Hof", "Corte", "Raad", "Curia")), text
    out, spans = _mask("Ms Delia Rada appealed. The Supreme Court (Rada) dismissed it.\n")
    assert "Rada" not in out, out


def test_l03_a_short_court_word_alone_is_spread_only_with_its_article_repair():
    text = ("The request came from the Rada ( Supreme Court , Ruritania ) . The Rada asks whether the rule applies. "
            "Rada Brickworks paid, and Rada signed.\n")
    spans = pr.legal_ref_spans_en(text, frozenset())
    kept = [text[s:e] for s, e in spans]
    alone = sorted({s for s, e in spans if text[s:e] == "Rada"})
    assert len(alone) == 2, kept                    # "the Rada (" and "The Rada asks": the court, with its article
    assert all(text[s - 4:s] in ("the ", "The ") for s in alone)


def test_l03_national_courts_stay_protected_repair_control():
    text = ("The Supreme Court (Hoge Raad), the Regional Court (Sąd Okręgowy), the Court of Cassation (Yargıtay), "
            "the Court of Appeal (Svea hovrätt), the Court of Cassation (Cour de cassation) and the Regional Court "
            "(Tribunal de grande instance) ruled. The Supreme Court (Rada) agreed.\n")
    kept = _protected(text)
    for name in ("Hoge Raad", "Sąd Okręgowy", "Yargıtay", "Svea hovrätt", "Cour de cassation",
                 "Tribunal de grande instance", "Rada"):
        assert name in kept, (name, kept)
    text = "The request came from the Kúria ( Supreme Court , Hungary ) . The Kúria asks whether the rule applies.\n"
    assert text.index("The Kúria asks") + 4 in {s for s, e in pr.legal_ref_spans_en(text, frozenset())}


# ------------------------------------------------------------- L02-company: a company before a court bracket

def test_l02_a_company_with_a_court_word_before_a_court_in_brackets_repair():
    for text, name in (
            ("The request came from the Rada Holdings Ltd ( Commercial Court , Ruritania ) . Rada Holdings Ltd "
             "paid.\n", "Rada"),
            ("The goods came from the Curia Capital Ltd ( Commercial Court , Ruritania ) file. Curia Capital Ltd "
             "paid.\n", "Curia"),
            ("It was sold by the Tribunal Media Group ( High Court ) last year.\n", "Tribunal Media"),
            ("It was sold by the Corte Brunetti LLP ( High Court ) last year.\n", "Brunetti"),
            ("The claim of the Corte Brunetti partnership ( High Court ) failed.\n", "Brunetti"),
            ("The claim of the Hof Quellbrook trading ( High Court ) failed.\n", "Quellbrook")):
        assert not any(name in v for v in _protected(text)), (text, _protected(text))
    out, spans = _mask("The request came from the Rada Holdings Ltd ( Commercial Court , Ruritania ) . Rada Holdings "
                       "Ltd paid.\n")
    assert "Rada" not in out, out


def test_l02_referring_courts_stay_protected_repair_control():
    text = ("The reference is from the Tribunal Supremo ( Supreme Court , Spain ) and the Audiencia Nacional ( "
            "National High Court , Spain ) and the Tribunal Superior de Justicia de Madrid ( High Court of Justice , "
            "Spain ) and the Cour de cassation ( Court of Cassation , France ) and the Tribunale Amministrativo "
            "Regionale per il Lazio ( Regional Administrative Court , Italy ) and the Bundesgerichtshof ( Federal "
            "Court of Justice , Germany ) and the Tribunal de commerce de Lyon ( Commercial Court , France ) .\n")
    kept = _protected(text)
    for name in ("Tribunal Supremo", "Audiencia Nacional", "Tribunal Superior de Justicia de Madrid",
                 "Cour de cassation", "Tribunale Amministrativo Regionale per il Lazio", "Bundesgerichtshof",
                 "Tribunal de commerce de Lyon"):
        assert name in kept, (name, kept)


# ----------------------------------------------------- L01: a surname that is an English dictionary word

def test_l01_a_witness_whose_surname_is_an_english_word_repair():
    for surname in ("Hood", "Glass", "Stark", "Keen", "Pine", "Vine", "Salt", "Seal"):
        for text in (f"Ellen {surname} gave evidence for the claimant. The {surname} Declaration was filed.\n",
                     f"The Declaration of Ellen {surname} in Support of the Motion was filed. The {surname} "
                     f"Declaration states the facts.\n",
                     f"The {surname} Declaration was filed. The Second {surname} Declaration followed.\n",
                     f"The {surname} Charter, the {surname} Protocol and the {surname} Pact were signed.\n",
                     f"Mr {surname} signed. The {surname} Declaration for the claimant was filed.\n"):
            assert not any(surname in v for v in _protected(text)), (text, _protected(text))
    out, spans = _mask("Ellen Hood gave evidence for the claimant. The Hood Declaration was filed in support.\n")
    assert "Hood" not in out, out


def test_l01_a_declaration_for_a_party_has_no_treaty_title_repair():
    # "for the claimant", "on behalf of": words of the sentence, no title of a treaty after the head word
    for text in ("The Paris Declaration for the claimant was filed.\n",
                 "The Second Jackson Declaration on behalf of the defendant was filed.\n"):
        assert not any("Declaration" in v for v in _protected(text)), _protected(text)


def test_l01_treaties_with_ordinary_words_stay_protected_repair_control():
    text = ("The Universal Declaration of Human Rights, the European Social Charter, the Additional Protocol, the "
            "Optional Protocol, the Kyoto Protocol, the Vienna Convention on the Law of Treaties, the International "
            "Covenant on Civil and Political Rights, the EU Charter, the Paris Protocol of 23 October 1954, the "
            "Stability Pact and the Convention against Torture apply.\n")
    kept = " | ".join(_protected(text))
    for name in ("Universal Declaration of Human Rights", "European Social Charter", "Additional Protocol",
                 "Optional Protocol", "Kyoto Protocol", "Vienna Convention", "International Covenant on Civil and "
                 "Political Rights", "EU Charter", "Paris Protocol", "Stability Pact"):
        assert name in kept, (name, kept)
    out, spans = _mask(text)
    assert out == text and not spans


# ------------------------------------------------------------------------------------- M12: "upon" and a town

def test_m12_upon_before_a_river_that_is_a_first_name_repair():
    for text in ("The order was served by Delia Marsh upon Don Tully v Harlow Brickworks Ltd [1998] 1 WLR 5.\n",
                 "The order was served by Delia Marsh upon Trent Holdings Ltd v Harlow Brickworks Ltd [1998] 1 WLR 5.\n",
                 "The order was served by Delia Marsh upon Tyne Lettings Ltd v Harlow Brickworks Ltd [1998] 1 WLR 5.\n"):
        kept = _cited(text)
        assert kept and not any("Delia" in v or "Marsh" in v for v in kept), kept
        out, spans = _mask(text)
        assert "Delia Marsh" in {v for k, v in spans if k == "PERSON"}, spans


def test_m12_the_real_upon_towns_repair_control():
    for town in ("Newcastle upon Tyne", "Kingston upon Hull", "Kingston upon Thames", "Burton upon Trent"):
        text = f"See {town} City Council v Harlow Brickworks Ltd [2001] 1 WLR 5.\n"
        assert f"{town} City Council" in _cited(text), _cited(text)


# ------------------------------------------------------------------- L04-dot: the full stop of a sentence

def test_l04_a_name_at_the_end_of_a_sentence_is_a_name_word_repair():
    b = lc.bundle("en")
    for word in ("Ike.", "Sia.", "Oe.", "Uab.", "Ood.", "Ohg."):
        assert lc.legal_form(word, b) is None, word
    assert lc.is_name_word("Ike.", b) and lc.is_name_word("Sia.", b)


def test_l04_the_forms_with_full_stops_inside_repair_control():
    b = lc.bundle("en")
    for word in ("I.K.E.", "IKE", "IKE.", "S.I.A.", "O.E.", "U.A.B", "OOD"):
        assert lc.legal_form(word, b) == "weak", word


# --------------------------------------------------------------- L24, L25: capitals and long appended tables

def test_l24_a_list_in_the_capitals_of_a_heading_repair():
    assert _numbers("APPLICATIONS NOS. 11111/00 AND 22222/00\nThe case.\n") == ["11111/00", "22222/00"]
    assert _numbers("APPLICATIONS NOS. 11111/00, 22222/00 AND NO. 33333/01\n") == ["11111/00", "22222/00", "33333/01"]


def test_l25_a_table_of_more_than_600_lines_repair():
    rows = "".join(f"{i}. | {10000 + i}/0{i % 10} | 01/02/2003 | applicant\n" for i in range(1, 801))
    assert len(_numbers("No. | Application no. | Lodged on | Applicant\n" + rows)) == 800
    # one cell on each line: four lines for one row
    cells = "".join(f"{i}.\n{20000 + i}/1{i % 10}\n01/02/2013\napplicant\n" for i in range(1, 401))
    assert len(_numbers("No.\nApplication no.\nLodged on\nApplicant\n" + cells)) == 400


def test_l25_a_head_on_every_second_line_is_read_once_repair(monkeypatch):
    # the head row again inside a table that is still read starts no second reading: each line is matched once
    calls = []

    class Probe:
        def __init__(self, rx):
            self._rx = rx

        def match(self, text, pos, endpos):
            calls.append(pos)
            return self._rx.match(text, pos, endpos)

    monkeypatch.setattr(dr, "_APP_ROW_RE", Probe(dr._APP_ROW_RE))
    text = "No. | Application no.\n" + "".join(f"{10000 + i}/05\nApplication no.\n" for i in range(1, 2001))
    assert len(_numbers(text)) == 2000
    assert len(calls) <= 2 * 2000 + 2, len(calls)


def test_l25_the_table_still_ends_repair_control():
    text = "Application no. | Applicant\n12345/05 | A\n" + "a line of the text\n" * 20 + "23456/06 was paid\n"
    assert _numbers(text) == ["12345/05"]
