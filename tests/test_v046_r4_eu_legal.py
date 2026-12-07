"""Invented-example unit tests for 0.4.6 round 4 EU legal text Rapide recall (Track 5)."""
from __future__ import annotations

from ragbase_shield.engine import Masker, MemoryStore


def _mask(text: str) -> str:
    return Masker(MemoryStore(locale="en"), locale="en", use_ner=False).mask(text).text


def test_t5_accented_hyphenated_pretokenised_initials_and_agents():
    text = (
        "Ireland , by É. Ní Chathasaigh , acting as Agent ,\n"
        "the Romanian Government , by C.-M . Vornicu-Stancu , acting as Agent ,\n"
        "represented by J.-M . Delacroix-Morel and C. Vasseur-Ribeiro , lawyers ,\n"
        "represented by M. Castanheira Kelmond and P. Arrieta Tervold , lawyers ,\n"
    )
    out = _mask(text)
    for name in ("É.", "Ní Chathasaigh", "C.-M", "Vornicu-Stancu", "J.-M", "Delacroix-Morel",
                 "Vasseur-Ribeiro", "Castanheira", "Kelmond", "Arrieta", "Tervold"):
        assert name not in out, (name, out)
    assert "Ireland" in out
    assert "Romanian Government" in out


def test_t5_eu_party_seat_acronym_and_foreign_org():
    text = (
        "Union des usagers des réseaux électriques ( UURE ) , established in Brussels ( Belgium ) ,\n"
        "By order of 3 December 2024 , Zelmora and UURE were granted leave to intervene.\n"
        "UURE contends that the rebates raised prices.\n"
        "The European Commission , established in Brussels , is the defendant.\n"
    )
    out = _mask(text)
    assert "Union des usagers" not in out, out
    assert "UURE" not in out, out
    assert "European Commission" in out, out


def test_t5_eu_company_lowercase_foreign_words_and_iso_forms():
    text = (
        "He worked for Dorvane dopravní kancelář a.s. and Kelmond advokátní kancelář s.r.o.\n"
        "Quorvex Transport GmbH & Co. KG and Zelmora Sp. k. appealed.\n"
    )
    out = _mask(text)
    for frag in ("Dorvane", "dopravní", "kancelář", "Kelmond", "advokátní", "Quorvex", "Zelmora"):
        assert frag not in out, (frag, out)


def test_t5_colon_roles_oj_signature_and_eu_address_tokenised():
    text = (
        "Advocate General : K. Dorvane\n"
        "Registrar : T. Ostrelin , Administrator\n"
        "The registered office is at Strada Brannfeld 7 , 410100 Brannfeld , Bihor County , Romania .\n"
        "For the Commission\n"
        "The President Ġorġ TERVOLD\n"
    )
    out = _mask(text)
    for frag in ("Dorvane", "Ostrelin", "Strada Brannfeld", "410100", "TERVOLD"):
        assert frag not in out, (frag, out)
    assert "Advocate General" in out
    assert "Registrar" in out
    assert "Commission" in out


def test_t5_cjeu_court_pseudonyms_and_fictitious_names():
    text = (
        "JUDGMENT OF THE COURT (Ninth Chamber)\n"
        "In Case C-9997/30 [Ostrelin],\n"
        "between\n"
        "AB,\n"
        "applicant,\n"
        "and\n"
        "European Commission,\n"
        "defendant.\n"
        "AB brought an action after Ostrelin submitted a request. Under Article 5 of Regulation (EU) 2019/9999, AB's claim succeeded.\n"
    )
    out = _mask(text)
    assert "Ostrelin" not in out, out
    assert "AB" not in out, out
    assert "European Commission" in out, out
    assert "Article 5" in out and "Regulation (EU) 2019/9999" in out, out


def test_t5_preliminary_ruling_nb_hyphen_pseudonyms_and_public_authorities():
    text = (
        "JUDGMENT OF THE COURT\n"
        "Case C\u2011123/24 [Bramble],\n"
        "REQUEST for a preliminary ruling under Article 267 TFEU,\n"
        "in the proceedings\n"
        "X\n"
        "v\n"
        "Staatssecretaris van Justitie en Veiligheid,\n"
        "12. In the present case, X applied for residence. The referring court found that X met the criteria.\n"
        "Joined Cases C\u2011400/22 and C\u2011401/22,\n"
        "in the proceedings\n"
        "A. B.,\n"
        "C\n"
        "v\n"
        "Dyrektor Krajowej Informacji Skarbowej,\n"
        "20. A. B. and C submitted observations.\n"
    )
    out = _mask(text)
    for frag in ("Bramble", "A. B."):
        assert frag not in out, (frag, out)
    assert "In the present case, X " not in out, out
    assert "that X met" not in out, out
    assert "and C submitted" not in out, out
    assert "C\u2011123/24" in out and "C\u2011400/22" in out and "C\u2011401/22" in out, out
    assert "Staatssecretaris van Justitie en Veiligheid" in out, out
    assert "Dyrektor Krajowej Informacji Skarbowej" in out, out


def test_t5_eu_cited_case_digraph_initials_and_addressed_to():
    text = (
        "JUDGMENT OF THE COURT (Ninth Chamber)\n"
        "In Case C\u20119999/30, Mr T.O. brought an action against Quorvex Transport GmbH.\n"
        "Judge K. Dorvane asked Mr T.O. a question.\n"
        "See the judgment of 4 May 2027, Tervold and Quorvex Transport v Commission (C\u20119998/25, EU:C:2027:999, paragraph 41).\n"
        "Advocate General: Sz. Dorvane\n"
        "Registrar: Ch. Vornicu\u2011Stancu, Administrator\n"
        "represented by Th. Kelmond, radca prawny,\n"
        "For the Commission\nOn behalf of the President\nT. ORVA\nMember of the Commission\n"
        "This Decision is addressed to Zelmora Holdings, Brussels.\n"
        "This Decision is addressed to the Member States.\n"
    )
    out = _mask(text)
    for frag in ("T.O.", "Quorvex", "Dorvane", "Tervold", "Vornicu", "Kelmond", "ORVA", "Zelmora"):
        assert frag not in out, (frag, out)
    assert "Commission" in out and "C\u20119998/25" in out and "EU:C:2027:999" in out, out
    assert "Member States" in out, out


def test_t5_detokenised_pretokenised_eu_text():
    text = (
        "JUDGMENT OF THE COURT ( Fifth Chamber )\n"
        "In Case C - 123 / 18 , Mr . T . O . , residing in Brannfeld ( Austria ) , brought an action against Zelmora S . A . ( hereinafter ' Zelmora ' ) .\n"
        "Judge K . Dorvane asked Mr . T . O . about Quorvex Sp . z o . o . and Nordisk a . s .\n"
        "represented by J . - M . Delacroix - Morel and Ms . Ilva Kelmond , lawyers ,\n"
        "Advocate General : Sz . Tervold\n"
        "Registrar : Ch . Vornicu - Stancu , Administrator\n"
        "See the judgment of 4 May 2017 , Ostrelin v Commission ( C - 456 / 15 , EU : C : 2017 : 123 ) .\n"
        "The Court , composed of A . Dorvane , President of the Chamber , K . Tervold ( Rapporteur ) and M . Kelmond , Judges ,\n"
    )
    out = _mask(text)
    for frag in ("T . O", "Zelmora", "Dorvane", "Quorvex", "Nordisk", "Delacroix", "Morel", "Kelmond", "Tervold", "Vornicu", "Stancu", "Ostrelin"):
        assert frag not in out, (frag, out)
    assert "C - 123 / 18" in out and "C - 456 / 15" in out and "EU : C : 2017 : 123" in out, out
    assert "Commission" in out and "Advocate General" in out and "Registrar" in out, out
