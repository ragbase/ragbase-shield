"""0.4.5 round 2 (refs), repair after the hostile review. Invented names, numbers and texts only.

D1  the last canary leaves a value alone inside an English legal span only when it is a ONE-WORD COMPANY value
    inside the name of a court, county, statute or rule; a person value and a cited-case party are always replaced.
D2  record references: a head noun ("report", "reference", "code"), plural nouns, "is" or a dash after the marker,
    a line break before the marker, two line breaks after "No." (business and police record forms).
D4  a US county name never takes a person name before it.
D5  a rule of procedure takes only a jurisdiction, Federal, Model, Uniform or Local before it.
D6  party X of a cited case never starts inside a person of the file (a name after a courtesy title).
D7  party Y may start with a lower-case brand letter ("v. iQuarry Corp.").
D8  "County of <Name>", "Parish of St. <Name>", "St. <Name> County", the abbreviated rule forms of The Bluebook
    table T1 and the Civil Procedure Rules of England and Wales.
D9  public-domain citations of US state courts (The Bluebook rule 10.3.3).
D10 public instruments, periods and docket entries after a record noun are no record reference.
D14 a county that shares its word with a client company stays readable.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from ragbase_shield.engine import Masker, MemoryStore
from ragbase_shield.engine import locale as lc
from ragbase_shield.engine.normalize import fold, tokens
from ragbase_shield.service import _outside_english_law


def protected(text: str) -> list[str]:
    f = fold(text)
    iv = lc.protected_intervals_en(text, f, tokens(f.text))
    return [text[s:e] for s, e in zip(iv._starts, iv._ends)]


def masked(text: str, lang: str = "en") -> str:
    return Masker(MemoryStore(locale=lang), locale=lang, language=lang, use_ner=False).mask(text).text


def _hit(text: str, value: str, kind: str):
    s = text.index(value)
    return SimpleNamespace(start=s, end=s + len(value), kind=kind, value=value)


EN = SimpleNamespace(locale="en")

# ---------------------------------------------------------------------------
# D1: the canary
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("text, value", [
    ("We act for Mr Ansel Torvik and Breck v Pendry [2014] EWCA Civ 12, which supports him.", "Ansel Torvik"),
    ("Served on Bertram Quayle Harris County, Texas residents on 4 May 2026.", "Bertram Quayle"),
    ("Ms Ines Garroway Rule of Professional Conduct 1.6 breach is alleged by the bar.", "Ines Garroway"),
    ("Meeting with Ms Ines Garroway (Garroway Looms Ltd) v Marlock [1999] 2 BCLC 77 was held.", "Ines Garroway"),
    ("Ansel Torvik of Torvik Haulage Ltd v Pendry [2014] EWCA Civ 12 is the authority.", "Ansel Torvik"),
])
def test_canary_never_drops_a_person_value(text, value):
    hit = _hit(text, value, "PERSON")
    assert _outside_english_law(text, [hit], EN) == [hit]


def test_canary_never_drops_a_one_word_person_value_inside_a_county():
    text = "Venue lies in the Circuit Court in and for Okeelanta County, Florida, as agreed in writing."
    hit = _hit(text, "Okeelanta", "PERSON")
    assert _outside_english_law(text, [hit], EN) == [hit]


def test_canary_never_drops_a_company_word_inside_a_cited_party():
    text = "The court followed Brackwell Farms Ltd v Ostley [2011] EWHC 410 (Ch) in this matter."
    hit = _hit(text, "Brackwell", "ORG")
    assert _outside_english_law(text, [hit], EN) == [hit]


def test_canary_drops_a_company_value_of_two_words_inside_a_county():
    text = "Venue lies in the Circuit Court in and for Fort Okeelanta County, Florida, as agreed."
    hit = _hit(text, "Fort Okeelanta", "ORG")
    assert _outside_english_law(text, [hit], EN) == []


def test_canary_keeps_a_surname_party_of_a_reported_case_readable():
    text = "The test is in Tremlow v Ashgate [1994] 2 WLR 77. The witness Mr Corwin Tremlow is no relation."
    party = _hit(text, "Tremlow", "PERSON")
    later = text.index("Tremlow", party.end)
    witness = SimpleNamespace(start=later, end=later + 7, kind="PERSON", value="Tremlow")
    assert _outside_english_law(text, [party, witness], EN) == [witness]


def test_canary_never_drops_a_person_word_inside_a_party_of_several_words():
    text = "The court followed Corwin Tremlow Haulage Ltd v Ashgate [1994] 2 WLR 77 in this matter."
    hit = _hit(text, "Tremlow", "PERSON")
    assert _outside_english_law(text, [hit], EN) == [hit]


def test_canary_keeps_a_jurisdiction_word_of_a_county_readable():
    text = "Venue lies in the Circuit Court in and for Okeelanta County, Florida, as agreed in writing."
    hit = _hit(text, "Florida", "PERSON")
    assert _outside_english_law(text, [hit], EN) == []


def test_canary_drops_a_one_word_company_value_inside_a_county_or_rule():
    text = ("Venue lies in the Circuit Court in and for Okeelanta County, Florida. Okeelanta will deliver. "
            "Discovery follows the Texas Rules of Civil Procedure.")
    inside = _hit(text, "Okeelanta", "ORG")
    later = text.index("Okeelanta", inside.end)
    outside = SimpleNamespace(start=later, end=later + 9, kind="ORG", value="Okeelanta")
    tx = _hit(text, "Texas", "ORG")
    assert _outside_english_law(text, [inside, outside, tx], EN) == [outside]


# ---------------------------------------------------------------------------
# D2 and D10: record references
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("text, value", [
    ("Your order number is 58301-2274-R and it ships today.", "58301-2274-R"),
    ("The tracking number is 9QW4471025583 for the parcel.", "9QW4471025583"),
    ("Crash Report No. 2025-0937741 lists three vehicles.", "2025-0937741"),
    ("Accident Report Number: 25-TR-90312 was obtained.", "25-TR-90312"),
    ("The collision report no. 2025-61833 was filed by the officer.", "2025-61833"),
    ("Police report number 25-118372 is attached.", "25-118372"),
    ("Police Incident No. PD-25-44817 was logged.", "PD-25-44817"),
    ("Escrow\nNo. 6619-3302", "6619-3302"),
    ("Order Number - 5583-1190", "5583-1190"),
    ("Order Number – 5583-1191", "5583-1191"),
    ("Orders Nos. 33710-4 and 33710-5 were refunded.", "33710-4"),
    ("Claim No.\n\n6620-1193", "6620-1193"),
    ("Your booking confirmation code is ZT4417Q.", "ZT4417Q"),
    ("Policies Nos. HH-5521-07 and HH-5521-08 lapsed.", "HH-5521-07"),
    ("The crash report 2025-0937742 shows the speed.", "2025-0937742"),
])
def test_new_record_forms_are_masked_whole(text, value):
    out = masked(text)
    assert value not in out, out
    for part in value.replace("/", "-").split("-"):
        if sum(c.isdigit() for c in part) >= 2:
            assert part not in out, out


@pytest.mark.parametrize("text", [
    "The order 2025/2231 of the Commission was published in the Official Journal.",
    "Order: 2025/2231",
    "Escrow 2025-Q4 releases are planned.",
    "The loan H2-2026 window closes soon.",
    "See the Court's Order No. 3317 (ECF No. 52) on the motion.",
    "The claim C-2025/0172 was referred to the court.",
    "Tracking code GA-778812-2 is the analytics tag of the site.",
    "The order is 5 days late and the claim is weak.",
    "Escrow - see the attached statement.",
    "The police report was short and the crash report was long.",
])
def test_public_instruments_periods_and_plain_words_stay_readable(text):
    assert masked(text) == text


# ---------------------------------------------------------------------------
# D4, D8, D14: counties
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("text, name", [
    ("Served on Bertram Quayle Harris County, Texas residents on 4 May.", "Quayle"),
    ("PLAINTIFF NORAH JANE PELLEW LAMAR COUNTY, ILLINOIS", "PELLEW"),
    ("Witness: Mr Corwin Fennick Polk County deputy, sworn.", "Fennick"),
])
def test_county_never_takes_a_person_name(text, name):
    assert not any(name in p for p in protected(text)), protected(text)


@pytest.mark.parametrize("text, kept", [
    ("Filed in the Superior Court of California, County of Santa Ynez, on 3 June.", "County of Santa Ynez"),
    ("The lien is recorded in the Parish of St. Avoyelle, Louisiana.", "Parish of St. Avoyelle, Louisiana"),
    ("Service was made in St. Corwin County, Missouri, last week.", "St. Corwin County, Missouri"),
    ("The venue is the District Court of Fort Belden County, Texas.", "Fort Belden County, Texas"),
    ("IN THE CIRCUIT COURT OF THE TENTH JUDICIAL CIRCUIT IN AND FOR OKEELANTA COUNTY, FLORIDA",
     "OKEELANTA COUNTY, FLORIDA"),
])
def test_county_forms_are_protected_whole(text, kept):
    assert any(kept in p for p in protected(text)), protected(text)


def test_county_shared_with_a_client_company_stays_readable():
    text = ("Quarrington Feed Inc. v. Marlock was filed in QUARRINGTON COUNTY, TEXAS. Quarrington Feed Inc. is our "
            "client and the venue lies in Quarrington County, Texas.")
    out = masked(text)
    assert "QUARRINGTON COUNTY, TEXAS" in out and "Quarrington County, Texas" in out
    assert "Quarrington Feed" not in out


def test_parish_shared_with_a_client_company_stays_readable():
    text = ("Our client Avoyelle Oak Builders LLC owns the lot. The lien is recorded in the Parish of St. Avoyelle, "
            "Louisiana. Avoyelle Oak Builders LLC disputes it.")
    out = masked(text)
    assert "Parish of St. Avoyelle, Louisiana" in out and "Avoyelle Oak" not in out


def test_company_named_after_a_county_stays_maskable():
    text = "Her carrier is Bayfen County Mutual Insurance Company of Texas."
    assert not any("Bayfen" in p for p in protected(text))


# ---------------------------------------------------------------------------
# D5, D8: rules
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("text, name", [
    ("Ms Ines Garroway Rule of Professional Conduct 1.6 breach is alleged.", "Garroway"),
    ("Counsel Ansel Torvik Rule of Civil Procedure 41 applies here.", "Torvik"),
])
def test_rule_never_takes_a_person_name(text, name):
    assert not any(name in p for p in protected(text)), protected(text)
    assert name not in masked(text)


@pytest.mark.parametrize("rule", [
    "N.Y. C.P.L.R. 5501(a)",
    "CPLR 3212",
    "Ill. S. Ct. R. 191(a)",
    "Pa. R.C.P. 1028",
    "Ohio Civ.R. 12(B)",
    "CPR r 31.16",
    "CPR Part 24",
    "CPR PD 57AD",
    "FPR r 9.15",
    "Illinois Supreme Court Rule 191",
    "Local Rule 7.1(a)",
    "ABA Model Rules of Professional Conduct",
    "New York Rules of Professional Conduct",
])
def test_rule_forms_are_protected(rule):
    text = "The application relies on " + rule + " and on nothing else."
    assert any(rule in p for p in protected(text)), protected(text)


def test_cpr_without_a_rule_number_is_not_a_rule():
    text = "She gave CPR 3 times before the ambulance came."
    assert not any("CPR" in p for p in protected(text))


# ---------------------------------------------------------------------------
# D6, D7, D9: cited cases
# ---------------------------------------------------------------------------


def test_party_x_never_starts_inside_a_titled_person():
    text = "We act for Mr Ansel Torvik and Breck v Pendry [2014] EWCA Civ 12, which supports him."
    out = masked(text)
    assert "Torvik" not in out and "Breck v Pendry [2014] EWCA Civ 12" in out


def test_party_x_never_takes_a_bracket_after_a_titled_person():
    text = "Meeting with Ms Ines Garroway (Garroway Looms Ltd) v Marlock [1999] 2 BCLC 77 was held."
    out = masked(text)
    assert "Ines" not in out and "Garroway" not in out
    assert "v Marlock [1999] 2 BCLC 77" in out


def test_party_x_stops_after_a_person_of_the_file_before_of():
    text = ("Mr Ansel Torvik called. Ansel Torvik of Torvik Haulage Ltd v Pendry [2014] EWCA Civ 12 was cited to him.")
    assert not any("Ansel" in p for p in protected(text)), protected(text)


def test_company_party_with_and_or_of_stays_whole():
    text = "See Bank of Avalon v Hale and Sons Ltd [2003] EWHC 77 (Comm), which we follow."
    assert any("Bank of Avalon v Hale and Sons Ltd [2003] EWHC 77 (Comm)" in p for p in protected(text))


def test_party_y_with_a_lower_case_brand_letter():
    text = "Ashcombe v. iQuarry Corp., 811 F. Supp. 2d 77 (S.D.N.Y. 2011), is close. Mr Corwin Fennick agrees."
    assert any("Ashcombe v. iQuarry Corp., 811 F. Supp. 2d 77 (S.D.N.Y. 2011)" in p for p in protected(text))
    out = masked(text)
    assert "Ashcombe v. iQuarry Corp., 811 F. Supp. 2d 77 (S.D.N.Y. 2011)" in out and "Fennick" not in out


@pytest.mark.parametrize("citation", [
    "Dorrance v. Kettleby, 2017 IL App (2d) 160331",
    "Pelham v. Strand Mills, 2020 UT 15",
    "Orrin v. Bask, 2016 WI App 9",
    "Marlock v. Harrow, 2018-Ohio-4410",
    "Ames v. Corder, 2021-NMCA-012",
    "Varne v. Ostry, 2019 OK CIV APP 7",
])
def test_public_domain_citation_stays_whole(citation):
    text = "The rule comes from " + citation + ", which binds Ms Ines Garroway."
    assert any(citation in p for p in protected(text)), protected(text)
    out = masked(text)
    assert citation in out and "Garroway" not in out


# ---------------------------------------------------------------------------
# French guard
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("text", [
    "Mme Odile Ferrand a saisi le tribunal ; la commande n° 58301-2274-R est en retard.",
    "M. Paul Ferrand, County of Santa Ynez, CPR r 31.16, Ashcombe v. iQuarry Corp., 2017 IL App (2d) 160331.",
    "Rapport d'accident n° 25-TR-90312 transmis par Mme Odile Ferrand le 3 mai 2024.",
])
def test_french_text_never_reaches_the_english_rules(text, monkeypatch):
    from ragbase_shield.engine import protect_refs_en as pr

    def boom(*a, **k):
        raise AssertionError("English rule called on French text")

    monkeypatch.setattr(pr, "legal_ref_spans_en", boom)
    monkeypatch.setattr(lc, "legal_ref_spans_en", boom)
    monkeypatch.setattr(lc, "_x_after_person", boom)
    out = masked(text, lang="fr")
    assert "Ferrand" not in out


def test_long_hostile_county_and_rule_text_is_fast():
    import time
    text = ("Mr Ansel Torvik Harris County County of St. St. Rule of Civil " * 3000) + "end."
    t = time.perf_counter()
    protected(text)
    assert time.perf_counter() - t < 3.0
