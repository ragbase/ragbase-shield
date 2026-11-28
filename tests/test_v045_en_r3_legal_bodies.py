"""Round 3 (legal lane), English court prose: the parties defined in the opening paragraph, the composition of the
Court, judges named by a post-nominal, families, firms of solicitors, private organisations, and what stays readable
(public bodies, treaties and their protocols, ordinary words after initials or after a rank word).

Rules: ``engine/en_legal_prose.py`` (5 to 9), ``engine/protect_refs_en.py`` (3), ``engine/en_orgs.py``
(``public_unit_before``), ``engine/en_people_r2.py`` (``_sentence_after_initials``, ranks), ``engine/locale.py``
(``_rank_noun``). Invented names, firms and places only; the courts, the Convention and its Protocols are real
public law.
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


def test_applicants_defined_in_brackets():
    text = ("1. The case originated in an application (no. 12121/30) against the Republic of Ruritania lodged with "
            "the Court under Article 34 of the Convention by a Ruritanian national, Grattor Bellwind (\"the "
            "applicant\"), and by three nationals, Aylin Varka, Mr Deniz Varka and Umut Varka (\"the applicants\"). "
            "The applicant company, Ostravin Kemi Holdings Ltd (\"the applicant company\"), joined.\n")
    out, spans = _mask(text)
    assert {"Grattor Bellwind", "Aylin Varka", "Deniz Varka", "Umut Varka"} <= set(_values(spans))
    assert "Ostravin Kemi Holdings Ltd" in _values(spans, "ORG")
    assert "a Ruritanian national," in out and "Mr PERSON_" in out


def test_composition_of_the_court():
    text = ("The European Court of Human Rights (Fourth Section), sitting as a Chamber composed of:\n"
            "Tavrek Olminsky, President,\nVelda Quorinne,\nMr Haldor Brissen,\nKestrin Vallow, judges,\n"
            "and Ostrid Pellarny, Section Registrar,\nHaving deliberated in private on 3 May 2031,\n"
            "Delivers the following judgment, which was adopted on that date:\n")
    out, spans = _mask(text)
    people = set(_values(spans))
    assert {"Tavrek Olminsky", "Velda Quorinne", "Haldor Brissen", "Kestrin Vallow", "Ostrid Pellarny"} <= people
    assert "May" not in people and "3 May 2031" in out
    assert "President," in out and "Section Registrar" in out and "European Court of Human Rights" in out


def test_judges_by_post_nominal_and_role_after_the_name():
    text = ("Quillby LJ and Hardimore J agreed; Lindenmoor JA dissented. Schedule J applies. The hearing was "
            "before Lusk Loucaidou, first substitute judge.\n")
    out, spans = _mask(text)
    people = set(_values(spans))
    assert {"Quillby", "Hardimore", "Lindenmoor", "Lusk Loucaidou"} <= people
    assert "LJ and" in out and "Schedule J applies" in out and "first substitute judge" in out


def test_family_named_by_its_surname():
    out, spans = _mask("The Ormancıoğlu family left the village, but the royal family stayed.\n")
    assert _values(spans) == ["Ormancıoğlu"]
    assert "the royal family" in out


def test_firms_of_solicitors():
    text = ("The applicant was represented by Brennick Holloway, solicitors in London. The second applicant was "
            "represented by Ms E. Tamsworth of Quill, Danbury and Fenwick, a solicitor practising in Leeds. The "
            "third was represented by Ms Ayla Kestrin, a lawyer practising in Lindau.\n")
    out, spans = _mask(text)
    orgs = set(_values(spans, "ORG"))
    assert {"Brennick Holloway", "Quill, Danbury and Fenwick"} <= orgs
    assert "Ayla Kestrin" in _values(spans) and "Ayla Kestrin" not in orgs


def test_private_organisations_and_their_acronyms():
    text = ("He was a member of an illegal armed organisation, the Dev-Kor (Revolutionary Path). Three members "
            "of the PKX were killed. The PKX (the Kestrel Workers' Party) is banned. He worked for the company "
            "Strellwick Television AB and for the newspaper Gazeta Pollna. Libertine, a non-governmental human rights "
            "organisation, intervened. The Society for the Protection of Unborn Hens (\"SPUH\"), an organisation of "
            "20,000 members, wrote, and SPUH wrote again. A group of companies (collectively, \"Blackmoor\") was "
            "formed. The Quellbach and Ostravin companies merged.\n")
    out, spans = _mask(text)
    orgs = set(_values(spans, "ORG"))
    for v in ("Dev-Kor", "Revolutionary Path", "PKX", "Kestrel Workers' Party", "Strellwick Television AB",
              "Gazeta Pollna", "Libertine", "SPUH", "Blackmoor", "Quellbach", "Ostravin"):
        assert v in orgs, v
    assert "illegal armed organisation" in out and "the newspaper COMPANY_" in out


def test_public_bodies_stay_readable():
    text = ("The Benefits Agency and the Foreign and Commonwealth Office replied. The Ministry of Justice, a public "
            "body, and the State Security Directorate, an organ of the State, wrote. The Swedish company and the "
            "national newspaper agreed. Mr Ostra Vell, Head of the Human Rights Legal Service, Ministry of Justice, "
            "was the Agent. A hearing took place in the Human Rights Building.\n")
    out, spans = _mask(text)
    assert not _values(spans, "ORG")
    for kept in ("Benefits Agency", "Foreign and Commonwealth Office", "Ministry of Justice", "Human Rights Legal "
                 "Service", "Human Rights Building", "Swedish company", "national newspaper"):
        assert kept in out, kept


def test_treaties_and_protocols_stay_readable():
    text = ("Protocol No. 11 to the Convention entered into force (Article 5 § 2 of Protocol No. 11). The Paris "
            "Protocol of 23 October 1954 and the German Unification Treaty apply, and so does Protocol no. 14. The "
            "applicant, Mr Ali Smolnev, signed the Smolnev Protocol.\n")
    out, spans = _mask(text)
    assert "Protocol No. 11 to the Convention" in out and "Article 5 § 2 of Protocol No. 11" in out
    assert "Paris Protocol of 23 October 1954" in out and "German Unification Treaty" in out
    assert "Protocol no. 14" in out
    assert "Smolnev Protocol" not in out  # a protocol named after a person of the file is not a treaty


def test_an_ordinary_word_after_initials_or_a_rank_is_no_name():
    text = ("Three of them were injured, including L.L. According to the medical report, L.L. had a bruise. The "
            "Departmental Committee on Corporal Punishment met. Corporal Hensby arrived. The punishment was "
            "reduced.\n")
    out, spans = _mask(text)
    people = _values(spans)
    assert "According" not in " ".join(people) and "Punishment" not in people
    assert "Hensby" in people and "According to the medical report" in out and "punishment was reduced" in out


def test_military_and_police_ranks_before_a_name():
    text = ("The court martial was composed of Squadron Leader Brockwith and Flight Lieutenant Wingsby. WDC "
            "Fletchmoor and Acting Deemster Newborough were heard, and Commissioner Cattanova wrote.\n")
    out, spans = _mask(text)
    people = set(_values(spans))
    assert {"Brockwith", "Wingsby", "Fletchmoor", "Newborough", "Cattanova"} <= people
    assert "Squadron Leader PERSON_" in out and "Acting Deemster PERSON_" in out


def test_capital_initials_with_one_verb_only_stay_readable():
    out, spans = _mask("Box ZW    Attending: client\nZW explained the order.\n")
    assert "ZW explained" in out


def test_initials_in_more_person_places():
    text = ("In November 2030, P.M., the applicant's mother, and O.K., his sister-in-law, met with M. on 2 July. "
            "The children P. and J. were taken into care. A certain E.K. sued. On 22 April 2029 DM telephoned the "
            "police and said that GL threatened her. DM stated that GL telephoned again. The DLP stated that it "
            "would review the case; the DLP stated it again. KYC is the firm's duty. Mr J Grainfield and Miss M "
            "replied. The B. and the plan.\n")
    out, spans = _mask(text)
    people = set(_values(spans))
    assert {"P.M", "O.K", "M", "P", "J", "E.K", "DM", "GL", "J Grainfield"} <= people
    assert "The DLP stated" in out and "The B. and the plan" in out and "KYC is" in out


def test_courts_with_accented_names_and_their_city_stay_readable():
    text = ("He studied at the Kestrelburg Technical University and was represented by a lawyer practising in "
            "Istanbul. He was tried by the İstanbul State Security Court and the 12th Assize Court of İstanbul, "
            "then by the Łódź Regional Court. Mr C. Pontrell, of the Geneva Bar, appeared before the Assize Court "
            "of the Canton of Geneva.\n")
    out, spans = _mask(text)
    for kept in ("İstanbul State Security Court", "12th Assize Court of İstanbul", "Łódź Regional Court",
                 "practising in Istanbul", "of the Geneva Bar", "Assize Court of the Canton of Geneva"):
        assert kept in out, kept
    assert "C. Pontrell" in _values(spans)


def test_a_place_short_form_of_a_company_is_the_place():
    text = ("He studied at the Istanbul Technical University. He was represented by a lawyer practising in "
            "Istanbul.\n")
    out, spans = _mask(text)
    assert "practising in Istanbul" in out
    assert "Istanbul Technical University" in _values(spans, "ORG")


def test_headings_of_the_law_police_and_amounts_are_no_names():
    text = ("II. RELEVANT DOMESTIC LAW AND PRACTICE\n\nIn a letter the Swiss Federal Police Office wrote; a meeting "
            "was held at Federal Police headquarters. The respondent State was to pay the applicant FRF 10,000 "
            "and TRL 5,000.\n")
    out, spans = _mask(text)
    assert not _values(spans, "ORG") and not _values(spans)
    assert out == text


def _protected(text: str) -> list[str]:
    from ragbase_shield.engine.protect_refs_en import legal_ref_spans_en

    return [text[s:e] for s, e in legal_ref_spans_en(text, frozenset())]


def test_the_convention_and_the_bodies_of_the_court_are_protected():
    # protected text is never masked, also not by a model find: "the Convention" defined in brackets would else
    # become a name and spread to every "Article 6 of the Convention"
    text = ("1. The case originated in an application (no. 10101/30) against Ruritania lodged under Article 34 of "
            "the Convention for the Protection of Human Rights and Fundamental Freedoms (“the Convention”) "
            "by Mr Orvan Telk. It was referred by the European Commission of Human Rights (“the Commission”)."
            " The Commission (First Chamber) gave notice; the Grand Chamber, the Chamber, the Registry, the Section "
            "Registrar and the Committee of Ministers acted. The Convention Centre Quellbridge and the Kestrel "
            "Chamber of Merchants replied. The Regional Court (Sąd Okręgowy) and the Court of Cassation "
            "(Yargıtay) ruled; the Supreme Court (Judge Varka) sat.\n")
    kept = _protected(text)
    for v in ("the Convention", "European Commission of Human Rights", "Commission", "First Chamber",
              "Grand Chamber", "Chamber", "Registry", "Section Registrar", "Committee of Ministers",
              "Sąd Okręgowy", "Yargıtay"):
        assert v in kept, v
    assert not any("Centre" in v or "Merchants" in v or "Varka" in v for v in kept)


def test_cited_cases_of_the_court_are_protected_but_not_the_case_itself():
    text = ("CASE OF TELK v. RURITANIA\n\n(Application no. 10101/30)\n\nIn the case of Telk v. Ruritania,\n"
            "1. The case originated in an application (no. 10101/30) against Ruritania lodged by a Ruritanian "
            "national, Mr Orvan Telk (\u201cthe applicant\u201d).\n"
            "2. See Varrow and Others v. the United Kingdom [GC], nos. 11111/01 and 11112/01, ECHR 2006-VI; Brannoc "
            "v. Ireland, 9 October 1979, § 24, Series A no. 32; Quist v. Ruritania, cited above, § 61; "
            "Delmas v. Bosnia and Herzegovina (dec.), no. 1234/06; "
            "compare Telk v. Ruritania (dec.), no. 10101/30, 2 March 2031.\n")
    kept = _protected(text)
    for v in ("Varrow and Others v. the United Kingdom [GC], nos. 11111/01 and 11112/01", "ECHR 2006-VI",
              "Brannoc v. Ireland", "Series A no. 32", "Quist v. Ruritania",
              "Delmas v. Bosnia and Herzegovina (dec.), no. 1234/06"):
        assert v in kept, v
    # the title of the case, its first line and its own earlier decision name the applicant
    assert not any("Telk" in v for v in kept)
    out, spans = _mask(text)
    assert "Telk" not in out and "10101/30" not in out
    assert "Varrow and Others v. the United Kingdom" in out and "Quist v. Ruritania" in out


def test_state_bodies_and_rules_of_procedure_are_protected():
    text = ("The Prime Minister and the Treasury replied, and members of Parliament voted; the Government submitted "
            "that the Ministry of the Interior, the Secretary of State for the Home Department, the Council of State "
            "and the Grand National Assembly agreed. Under the Rules of Procedure (Army) 1972 the Public "
            "Prosecutor's Office acted. Parliament Street Holdings Ltd and the Government Hill Partnership sued.\n")
    kept = _protected(text)
    for v in ("Prime Minister", "Treasury", "Parliament", "Government", "Ministry of the Interior",
              "Secretary of State for the Home Department", "Council of State", "Grand National Assembly",
              "Rules of Procedure (Army) 1972", "Public Prosecutor"):
        assert v in kept, v
    assert not any("Street" in v or "Hill" in v for v in kept)
    # an office before a name never takes the name ("Prime Minister Varka"), "OJ Simpson" is no Official Journal
    kept2 = _protected("Prime Minister Varka spoke; OJ Simpson replied; the Student Union (SU) met.\n")
    assert not any("Varka" in v or "Simpson" in v or "SU" in v for v in kept2)


def test_social_security_armed_forces_ministers_and_court_acronyms_are_protected():
    # "Social Security" read once as a company would else spread to "social-security contributions" and into
    # the name of the Act
    text = ("She paid social-security contributions; the annual Social Security budget rose under the Social "
            "Security and Benefits Act 1992. He petitioned the Army. The Scottish Minister of State wrote. The "
            "Supreme Administrative Court (Regeringsrätten), the Supreme Court (Høyesterett), the Court "
            "of Justice of the European Union (ECJ) and the Employment Appeal Tribunal (“EAT”) agreed. "
            "Minister Varka said so.\n")
    kept = _protected(text)
    for v in ("Social Security", "Army", "Minister of State", "Regeringsrätten", "Høyesterett", "ECJ",
              "EAT"):
        assert v in kept, v
    assert not any("Varka" in v for v in kept)
