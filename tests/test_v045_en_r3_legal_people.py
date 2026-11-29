"""Round 3 (legal lane), English court and EU legal prose: people named by initials and in apposition, the
application number of the case itself.

Rules (``engine/en_legal_prose.py``, ``engine/detectors_refs_en.py`` part 4): the writing style of the judgments
of the European Court of Human Rights and of the EU courts. Invented names, numbers and places only; the courts,
the Convention and its articles are real public law.
"""
from __future__ import annotations

from ragbase_shield.engine import Masker, MemoryStore


def _mask(*texts: str):
    m = Masker(MemoryStore(locale="en"), locale="en", use_ner=False)
    res = None
    for t in texts:
        res = m.mask(t)
    last = texts[-1]
    return res.text, [(s.kind, last[s.start:s.end]) for s in res.spans]


def _values(spans, kind="PERSON"):
    return [v for k, v in spans if k == kind]


OPENING = (
    "PROCEDURE\n\n1. The case originated in an application (no. 98765/31) against the Republic of Ruritania "
    "lodged with the Court under Article 34 of the Convention for the Protection of Human Rights and Fundamental "
    "Freedoms (\"the Convention\") by a Ruritanian national, Mr Tavrek Olminsky (\"the applicant\"), on "
    "14 March 2031.\n\n2. The applicant was represented by Ms Velda Quorinne, a lawyer practising in Lindau.\n\n"
    "3. In application no. 98765/31 the applicant complained under Article 6 § 1 of the Convention. The Court "
    "referred to Olvenko v. Ruritania, no. 45678/29, § 41, 12 May 2030, and Rule 39 of the Rules of Court.\n"
)


def test_own_application_number_is_masked_and_cited_numbers_stay():
    out, spans = _mask(OPENING)
    refs = _values(spans, "CASE_REF")
    assert refs.count("98765/31") == 2  # the opening paragraph and the same number again
    assert "Olvenko v. Ruritania, no. 45678/29, § 41" in out
    assert "Article 34 of the Convention" in out and "Rule 39 of the Rules of Court" in out
    assert "Article 6 § 1 of the Convention" in out


def test_several_application_numbers_in_the_opening():
    text = ("1. The case originated in three applications (nos. 11223/30, 11224/30 and 11225/30) against the "
            "Republic of Ruritania lodged with the Court under Article 34 of the Convention by three Ruritanian "
            "nationals.\n")
    out, spans = _mask(text)
    assert _values(spans, "CASE_REF") == ["11223/30", "11224/30", "11225/30"]
    assert "(nos. CASEREF_" in out


def test_numbers_in_citations_stay_and_numbers_of_other_applications_are_masked():
    text = ("The Court has examined a similar complaint in Quessant v. Ruritania (dec.), no. 33445/28, "
            "9 June 2029, and in the case of Ostrava v. Ruritania (application no. 77889/26). It decided to join "
            "the application to other applications (nos. 55667/27, 55668/27 and 55669/27). Application "
            "no. 66778/27 was lodged by her husband.\n")
    out, spans = _mask(text)
    refs = _values(spans, "CASE_REF")
    assert "no. 33445/28" in out and "(application no. 77889/26)" in out
    assert {"55667/27", "55668/27", "55669/27", "66778/27"} <= set(refs)


def test_courtesy_title_before_initials_only():
    text = ("The applicant's neighbour, Mr F.Ö., and Ms Kh.Yu. gave evidence. Mrs T. was not heard. "
            "Mr A.B. later said that he had left.\n")
    out, spans = _mask(text)
    people = _values(spans)
    assert {"F.Ö", "Kh.Yu", "T", "A.B"} <= set(people)
    assert "Mr PERSON_" in out and "Mrs PERSON_" in out  # the title stays readable
    assert "Mr A.B." not in out


def test_title_initials_then_surname_is_one_name():
    out, spans = _mask("The applicant was represented by Mr A. Quorinne, a lawyer.\n")
    assert "A. Quorinne" in _values(spans)


def test_given_name_and_initial_of_the_surname():
    text = ("The applicant's sister, Ms Zalvina B., and her neighbour Ruslan Kh. were questioned. Ms Zalvina "
            "Aslanovna B. was not.\n")
    out, spans = _mask(text)
    people = _values(spans)
    assert "Zalvina B" in people and "Ruslan Kh" in people and "Zalvina Aslanovna B" in people
    assert " B.," not in out and "Kh. were" not in out


def test_letters_after_labels_stay():
    text = ("See Annex B. The plan is in Schedule C. The firm scored Grade A. The parties met in Hall D.\n")
    out, spans = _mask(text)
    assert not _values(spans)
    assert out == text


def test_initials_alone_in_a_person_place():
    text = ("A witness, A.K., stated that he had seen the applicant. Officers K.L., M.N. and O.P. arrived later. "
            "The applicant's brother G.Kh. was arrested. R.T. testified that the door was open. "
            "S.V.'s statement was read out.\n")
    out, spans = _mask(text)
    people = set(_values(spans))
    assert {"A.K", "K.L", "M.N", "O.P", "G.Kh", "R.T", "S.V"} <= people


def test_initials_of_a_person_found_again_in_the_text():
    text = ("The applicant's cousin, Mr D.R., was detained. Later the investigator questioned D.R. again and "
            "D.R. was released.\n")
    out, spans = _mask(text)
    assert _values(spans).count("D.R") == 3


def test_dotted_abbreviations_are_not_people():
    text = ("The U.S. and the U.K. authorities, e.g. in 2030, and the E.U. agreed. Halvor Tenders S.A. and "
            "Quellbach N.V. signed a contract with Ph.D. students. The U.S. stated that it agreed.\n")
    out, spans = _mask(text)
    people = _values(spans)
    for v in ("U.S", "U.K", "E.U", "S.A", "N.V", "Ph.D", "U.S."):
        assert v not in people
    assert "The U.S. and the U.K. authorities" in out


def test_names_in_apposition_to_a_relative_or_a_witness():
    text = ("On 12 January 2030 the applicant and his brother, Hüsnü Kavraklıoğlu, were arrested. The applicant's "
            "cousin, Aslanbek Tkhamokov, and a neighbour, Ivanka Petrovska-Lind, gave statements. Her son Ruslan "
            "was at school.\n")
    out, spans = _mask(text)
    people = set(_values(spans))
    assert {"Hüsnü Kavraklıoğlu", "Aslanbek Tkhamokov", "Ivanka Petrovska-Lind", "Ruslan"} <= people


def test_names_listed_after_a_plural_word():
    out, spans = _mask("His children, Aylin, Deniz and Umut, live with him.\n")
    assert {"Aylin", "Deniz", "Umut"} <= set(_values(spans))


def test_apposition_never_takes_a_place_a_body_or_a_word():
    text = ("His brother, Police Constable at the time, left. The victim, the applicant's wife, was heard. "
            "The applicant's son, Lindau Regional Court, and the witnesses, the Ministry of Justice, replied. "
            "Her neighbour, Monday, said nothing. His employer, Brackwater Logistics Ltd, paid him.\n")
    out, spans = _mask(text)
    people = _values(spans)
    for v in ("Police Constable", "Lindau Regional Court", "Ministry of Justice", "Monday", "Brackwater Logistics"):
        assert v not in people
    assert "Ministry of Justice" in out and "Lindau Regional Court" in out


def test_french_text_never_reaches_the_english_rules(monkeypatch):
    from ragbase_shield.engine import detectors_refs_en as dre
    from ragbase_shield.engine import en_legal_prose as enlp

    text = ("Le témoin, A.K., a déclaré que M. Kh.Yu. était présent. L'affaire trouve son origine dans une "
            "requête (no 98765/31) dirigée contre la République de Ruritanie, comme dans l'affaire qui "
            "originated in an application (no. 98765/31).\n")
    m = Masker(MemoryStore(locale="fr"), locale="fr", language="fr", use_ner=False)
    before = m.mask(text).text

    def boom(*_a, **_k):
        raise AssertionError("an English legal-prose rule ran on French text")

    monkeypatch.setattr(enlp, "person_spans", boom)
    assert dre.find_en_application_numbers.langs == ("en",)
    m2 = Masker(MemoryStore(locale="fr"), locale="fr", language="fr", use_ner=False)
    assert m2.mask(text).text == before
