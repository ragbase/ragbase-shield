"""Round 3 (legal lane), English EU legal texts: companies of the member states by their legal form, the short names
given in brackets, street addresses after a registered-office or residence cue, and what stays readable (EU acts,
ECLI and CELEX numbers also with spaces around their marks, the operative verbs, towns with their country, headings,
institutions and Member States).

Rules: ``engine/en_legal_prose.py`` (10), ``engine/protect_refs_en.py`` (5), ``engine/en_orgs.py``
(``operative_verb_trimmed``, ``legal_prose_body``). The texts imitate both the plain layout and the layout of an
export that splits every token (a space before commas, brackets and full stops). Invented names, firms and streets
only; the EU institutions, acts and courts are real public law.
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


def _values(spans, kind):
    return [v for k, v in spans if k == kind]


def test_companies_of_member_states_by_legal_form_and_their_short_names():
    text = ("2 The request has been made in proceedings between Jasvik Elektro sp. z o.o. ( ' Jasvik ' ) and "
            "Lumivaara Finanza S.à r.l. ( ' LF ' ) . Brodmora Preluk d.d. , Kinderkas Scheldenoord vzw , Lagar do "
            "Vale Formosinho , Lda , Bečvanská ocel a.s. and Spiti kai Fosaki OE replied . Later , Jasvik and LF "
            "paid .\n")
    out, spans = _mask(text)
    orgs = set(_values(spans, "ORG"))
    for v in ("Jasvik Elektro sp. z o.o.", "Jasvik", "Lumivaara Finanza S.à r.l.", "LF", "Brodmora Preluk d.d.",
              "Kinderkas Scheldenoord vzw", "Lagar do Vale Formosinho , Lda", "Bečvanská ocel a.s.",
              "Spiti kai Fosaki OE"):
        assert v in orgs, v
    # a legal form of one member state narrows the company down: it is masked with the name (as the forms of one
    # jurisdiction of the English rules); the forms of several states and the common forms stay readable
    assert "sp. z o.o." not in out and "S.à r.l." not in out and "d.d." not in out and ", Lda" not in out
    assert out.count("Jasvik") == 0
    out2, spans2 = _mask("The note is payable to Brackwater Lending LLC and to Quarzwerk Lindenau GmbH .\n")
    assert "LLC" in out2 and "GmbH" in out2


def test_street_addresses_after_a_registered_office_or_a_residence():
    text = ("Kuitavaara Oyj , with its registered office at Kuitukatu 44 , 53999 Lappeenranta , Finland , produces "
            "pulp . Hervalia NV , whose registered office is at Ankerplaatsstraat 610 , 2099 Antwerp , Belgium . "
            "Mr Ostrik , residing at ul . Spacerowa 270 , 56-499 Olesnica , Poland , appealed . Ovalis SA is "
            "established in Jaén ( Spain ) .\n")
    out, spans = _mask(text)
    addresses = _values(spans, "ADDRESS")
    assert "Kuitukatu 44 , 53999 Lappeenranta , Finland" in addresses
    assert "Ankerplaatsstraat 610 , 2099 Antwerp , Belgium" in addresses
    assert "ul . Spacerowa 270 , 56-499 Olesnica , Poland" in addresses
    assert "established in Jaén ( Spain )" in out  # a town with no number is a place, it stays readable
    assert "produces pulp" in out and "appealed" in out


def test_a_us_address_after_a_residence_cue_stays_with_the_english_rules():
    # a house number of four digits before its street is no continental postcode: the provider keeps its name as a
    # company and the address starts at the house number
    text = ("He lives at Birchwood Larch Supported Living, 1400 Fernhill Loop NE, Lake Stevens, WA 98258, a "
            "supported living provider. Notice was given to Birchwood Larch Supported Living.\n")
    out, spans = _mask(text)
    assert _values(spans, "ORG") == ["Birchwood Larch Supported Living"] * 2
    assert "1400 Fernhill Loop NE, Lake Stevens, WA 98258" in _values(spans, "ADDRESS")
    assert "He lives at COMPANY_A, ADDRESS_1, a supported living provider" in out


def test_eu_references_stay_readable_also_with_spaces():
    text = ("( Air transport , Regulation ( EC ) No 261/2004 , Article 5(3) , Compensation )\n"
            "According to recital 14 of Regulation No 261/2004 , the obligations apply .\n"
            "Case C-158/25 , Jasvik Elektro sp. z o.o. , ECLI:EU:C:2026:812\nCELEX number : 62025CJ0158\n"
            "Directive 2003/109/EC and Commission Implementing Regulation ( EU ) 2019/1793 apply .\n")
    out, spans = _mask(text)
    for kept in ("Regulation ( EC ) No 261/2004", "Regulation No 261/2004", "ECLI:EU:C:2026:812", "62025CJ0158",
                 "Directive 2003/109/EC", "Regulation ( EU ) 2019/1793", "Case C-158/25"):
        assert kept in out, kept
    assert not _values(spans, "CASE_REF")


def test_operative_part_town_with_country_and_headings():
    text = ("The flight from Düsseldorf ( Germany ) to Heraklion ( Greece ) arrived at Heraklion at 14.55 .\n"
            "3 . RELEVANT MARKETS\n"
            "On those grounds , the Court hereby :\n1 . Dismisses the action ;\n"
            "2 . Orders Norvika Fiberteknik AB to bear its own costs .\n")
    out, spans = _mask(text)
    assert "arrived at Heraklion" in out and "RELEVANT MARKETS" in out
    assert "Orders COMPANY_" in out and "Norvika" not in out
    assert "Dismisses the action" in out


def test_institutions_and_member_states_stay_readable():
    text = ("The European Commission , the Council of the European Union and the Kingdom of Belgium submitted "
            "observations , and the European Union Intellectual Property Office ( EUIPO ) replied . The shares of "
            "the company SA were sold .\n")
    out, spans = _mask(text)
    assert not _values(spans, "ORG")
    assert out == text


def test_eu_bodies_journals_and_referring_courts_are_protected():
    from ragbase_shield.engine.protect_refs_en import legal_ref_spans_en

    text = ("JUDGMENT OF THE GENERAL COURT ( Fourth Chamber , Extended Composition ) . The European Union "
            "Intellectual Property Office ( EUIPO ) and the European Medicines Agency ( EMA ) replied . Officials of "
            "the Directorate-General for Competition and of DG MOVE acted .\nREQUEST for a preliminary ruling under "
            "Article 267 TFEU from the Consiglio di Stato ( Council of State , Italy ) and from the Banco Ostrado "
            "( Ostrado Bank ) .\nIn proceedings Edilvalle Brunetti S.r.l. v Comune di Castelpiano , Article 47 of the "
            "Charter ( ' the Charter ' ) applies . ( 1 ) OJ C , C/2025/4123 , 12.9.2025 ; Belgisch Staatsblad of 31 "
            "May 2018 .\n")
    kept = [text[s:e] for s, e in legal_ref_spans_en(text, frozenset())]
    for v in ("Fourth Chamber", "Extended Composition", "EUIPO", "EMA", "Directorate-General for Competition",
              "DG MOVE", "Consiglio di Stato ( Council of State , Italy )", "Comune di Castelpiano", "the Charter",
              "OJ C , C/2025/4123", "Belgisch Staatsblad"):
        assert v in kept, v
    assert not any("Banco" in v or "Ostrado" in v or "Brunetti" in v for v in kept)


def test_a_national_court_in_its_own_language_and_its_later_uses_are_protected():
    from ragbase_shield.engine.protect_refs_en import legal_ref_spans_en

    text = ("Zagyvaparti applied to the Szolnoki Törvényszék Cégbírósága ( Company "
            "Registration Court , Hungary ) . An appeal lies before the Kúria ( Supreme Court , Hungary ) . The "
            "Kúria asks whether . The Amtsgericht Lindwerder ( Local Court , Lindwerder ) decided ; the "
            "Amtsgericht Lindwerder stayed the proceedings . The case of the Brennick Holdings ( Court of Appeal ) "
            "failed .\n")
    kept = [text[s:e] for s, e in legal_ref_spans_en(text, frozenset())]
    assert "Szolnoki Törvényszék Cégbírósága ( Company Registration Court , Hungary )" in kept
    # the name alone is protected at each of its uses (the first one inside the whole first mention)
    assert kept.count("Kúria") == 2 and kept.count("Amtsgericht Lindwerder") == 2
    assert not any("Brennick" in v for v in kept)  # a company before a court in brackets is no court
