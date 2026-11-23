"""0.4.5 round 2 (group "ids"), repair after the hostile review. Each case is invented (no value, name or sentence
of the development sets A to D). Sources: county recorder practice (Utah entry numbers, year-prefixed and glued
instrument numbers), New York and Virginia tax map numbers (SBL, GPIN), UCC Article 9 forms (UCC1, UCC3, UCC5, UCC11)
and state file numbers, Companies House prefixes (OE: register of overseas entities, 2022), the Charity Commission
for Northern Ireland (NIC + 6 digits), the Irish Charities Regulator (RCN) and Revenue (CHY), FMCSA dockets (MC, MX,
FF), AAMVA licence classes, USPS state codes, DVLA marks, Tailte Eireann folios (county letter pair, F or L), Gas Safe
Register, platform user names (Reddit "u/").

NEW: left readable by the round 1 engine (45af1d1, RAN) and masked whole here. KEEP_ALIVE: already masked by round
1, guard against a loss. NEGATIVE: ordinary English legal and business text, unchanged."""
from __future__ import annotations

import re

import pytest

from ragbase_shield.engine import Masker, MemoryStore
from ragbase_shield.engine import detectors as det
from ragbase_shield.engine import detectors_en_ids as eid


def masked(text: str, lang: str = "en") -> str:
    return Masker(MemoryStore(locale=lang), locale=lang, language=lang, use_ner=False).mask(text).text


def assert_gone(value: str, out: str, text: str) -> None:
    """The whole value is gone, and no piece of 3 or more characters of it is left."""
    assert value not in out, out
    rest = text.replace(value, " ")
    for piece in re.split(r"[\s\-/*.]+", value):
        if len(piece) >= 3:
            assert out.count(piece) <= rest.count(piece), (piece, out)


NEW = [
    ('K09', "Entry No. 14420917 was recorded in the Utah County Recorder's office.", ['14420917']),
    ('K09', 'Tax Map Parcel No. 118-07-22.03 is assessed to the trust.', ['118-07-22.03']),
    ('K09', 'A UCC-3 continuation was lodged, file no. 2024 7741182, before the lapse.', ['2024 7741182']),
    ('K09', 'The deed recorded 7/11/2023, Inst. 2023045512, transferred the lot.', ['2023045512']),
    ('K08', 'Greyloch Fabrication Limited, a company incorporated in Scotland (SC722104).', ['SC722104']),
    ('K08', 'Registered Charity Number (RCN): 20177204', ['20177204']),
    ('K08', 'Docket: interstate authority MC-918274 (broker).', ['918274']),
    ('K11', 'His current account, number ending 6604, was overdrawn.', ['6604']),
    ('K13', 'CDL Class B No. 55219084 expired last year.', ['55219084']),
    ('K13', "the rental's plate (Arizona) RTD 5170 was logged", ['RTD 5170']),
    ('K12', 'Date of birth _________ 23/04/1964', ['23/04/1964']),
    ('K15', 'her GitLab account - moss-ledger - has the code', ['moss-ledger']),
    ('K09', 'The easement was recorded as Doc. No. 2021R0045187 in the county records.', ['2021R0045187']),
    ('K09', 'Instrument Number 202300118745 of the Official Public Records of the county.', ['202300118745']),
    ('K09', 'The mortgage is at Book 3312, Page 77, Document No. 0098812.', ['0098812']),
    ('K09', 'APN: 5432-019-024 (vacant lot)', ['5432-019-024']),
    ('K09', 'PIN 14-28-207-031-1012 is the condominium unit.', ['14-28-207-031-1012']),
    ('K09', 'Parcel No. 23.017.02.0044 on the county tax roll', ['23.017.02.0044']),
    ('K09', 'The farmhouse is in Folio LN18842L (County Londonderry).', ['LN18842L']),
    ('K09', 'Register of Freeholders, Folio DN4410, shows the charge.', ['DN4410']),
    ('K09', 'UCC Financing Statement No. 2023 3318821 was filed with the Secretary of State.', ['2023 3318821']),
    ('K09', 'A fixture filing was recorded as Instrument No. 2019-0067123.', ['2019-0067123']),
    ('K09', "The bank's UCC-1 # 220044118827 covers all equipment.", ['220044118827']),
    ('K09', 'The lien (Inst. No. 2022-0044512) was released in full.', ['2022-0044512']),
    ('K08', "Kestle Partners LLP (OC412233) is the landlord's agent.", ['OC412233']),
    ('K08', 'Halden Holdings S.A., an overseas entity (OE004412), owns the freehold.', ['OE004412']),
    ('K08', 'The appeal is run by Glenbrae Trust, OSCR number SC044881.', ['SC044881']),
    ('K08', 'The school is a charity (CHY 18842) under the Taxes Consolidation Act.', ['CHY 18842']),
    ('K08', 'The trailer was hauled by Pennine Freight Inc., USDOT 3104452.', ['3104452']),
    ('K08', 'Broker authority MC# 1045512 was revoked.', ['1045512']),
    ('K08', "The engineer's Gas Safe ID 7712045 is on the record.", ['7712045']),
    ('K08', 'Acas EC certificate number: R220011/25/63', ['R220011/25/63']),
    ('K08', 'The cattle came from herd number 382211 in County Down.', ['382211']),
    ('K08', 'the CPH number is 12/104/0033 for the yard', ['12/104/0033']),
    ('K11', 'The direct debit hits the checking account ending with 0457.', ['0457']),
    ('K11', 'Statement for a/c ending 8812 attached.', ['8812']),
    ('K11', 'Building society roll no. 0012-4477-21 for the ISA.', ['0012-4477-21']),
    ('K11', 'Premium Bonds holder number 112233445 won a prize.', ['112233445']),
    ('K11', 'the account that ends in 5521 was closed in May', ['5521']),
    ('K13', 'licence plate (CA) 7ABC123 was read by the camera', ['7ABC123']),
    ('K13', 'DL No. ..... W123-456-78-901-0 (Florida)', ['W123-456-78-901-0']),
    ('K13', 'CDL-A No. 44120988 issued in Missouri.', ['44120988']),
    ('K12', 'Birth date ........ 14 February 1966', ['14 February 1966']),
    ('K12', 'D.O.B.: | 30/01/1958 |', ['30/01/1958']),
    ('K12', 'Date of birth __________ 2 June 1961', ['2 June 1961']),
    ('K12', 'DOB …… 11/12/1970', ['11/12/1970']),
    ('K12', 'Date of Birth (MM/DD/YYYY): . . . . 07/04/1968', ['07/04/1968']),
    ('K15', 'her Pinterest profile (larkfield_makes) shows the designs', ['larkfield_makes']),
    ('K15', 'website: kestrelvine-legal.example', ['kestrelvine-legal.example']),
    ('K15', 'Write to p.ward@glenholt.example; the glenholt.example site has the forms.', ['glenholt.example']),
    ('K15', 'He posted on Reddit as u/quarry_fox about the lease.', ['quarry_fox']),
    ('K09', 'Doc No.: 2017-0081123-00 (re-recorded)', ['2017-0081123-00']),
    ('K09', 'The assignment was recorded under Reception No. 2234418 in the county.', ['2234418']),
    ('K09', 'Recording No. 20190314000552, Snohomish County Auditor.', ['20190314000552']),
    ('K09', 'GPIN 7729-41-5521 (rural parcel)', ['7729-41-5521']),
    ('K09', 'Tax Map No. 101-2-17 lies in the flood zone.', ['101-2-17']),
    ('K09', 'Folio CK22104F of the Register, County Cork.', ['CK22104F']),
    ('K09', 'FOLIO NO. AR40012L', ['AR40012L']),
    ('K09', 'the deed recorded as Instrument 2015-0099812 conveyed the strip', ['2015-0099812']),
    ('K08', 'Ferncastle Care CIO (CE014862) runs the home.', ['CE014862']),
    ('K08', 'Registered charity number 1166201 (England and Wales)', ['1166201']),
    ('K08', 'The appeal funds go to NIC104455 under the scheme.', ['NIC104455']),
    ('K08', 'Carrier MX-412298 crossed at the border.', ['412298']),
    ('K08', 'Plumbing licence no. PL-0041127 (state board)', ['PL-0041127']),
    ('K08', 'Flock mark UK 512244 on the ewes.', ['UK 512244']),
    ('K08', 'Commission No. FF 228841 (Florida notary)', ['FF 228841']),
    ('K11', 'Joint account, no. ending 3390, at the branch.', ['3390']),
    ('K13', 'Ohio license plate (OH) JRT 5521 on the van', ['JRT 5521']),
    ('K13', 'CDL Class B #: 77812045', ['77812045']),
    ('K13', 'Driver licence no. ......... 77310452 (OK)', ['77310452']),
    ('K12', 'Date of birth: | 3 May 1970 | Nationality: Irish', ['3 May 1970']),
    ('K12', 'DOB ____ 09/09/1962', ['09/09/1962']),
    ('K12', 'Birth Date . . . . . . . . 21 March 1959', ['21 March 1959']),
    ('K15', 'His Patreon page (cobble_and_quill) took the payments.', ['cobble_and_quill']),
    ('K15', 'her YouTube channel - fenwick-builds - shows the work', ['fenwick-builds']),
]

KEEP_ALIVE = [
    ('K08', 'Charity Commission for Northern Ireland, registration NIC107712', ['NIC107712']),
    ('K09', "Recorder's File No. 9104110882 shows the plat amendment.", ['9104110882']),
    ('K09', 'Property Index Number: 17-04-411-022-0000', ['17-04-411-022-0000']),
    ('K08', 'Pinewood Care Home Limited, registered in England and Wales (No. 10223344).', ['10223344']),
    ('K08', 'a charity registered in England and Wales, number 1180044', ['1180044']),
    ('K08', 'She holds real estate sales agent license no. 0551204.', ['0551204']),
    ('K08', 'Contractor license CGC1521188 is active and in good standing.', ['CGC1521188']),
    ('K08', 'The solicitor (SRA ID: 551203) acted for both parties.', ['551203']),
    ('K08', 'Firm reference no. 788123 appears on the FCA register.', ['788123']),
    ('K11', 'Pay Lakeside Federal Credit Union, account no. 0012233445, by Friday.', ['0012233445']),
    ('K11', 'Routing & Transit No. 322271627 appears on the cheque.', ['322271627']),
    ('K11', 'Ellerby Mutual Building Society (account 33221144) froze the funds.', ['33221144']),
    ('K13', 'registration number YD15 HRK was on the parking ticket', ['YD15 HRK']),
    ('K13', 'a grey Ford Fiesta, reg FG63 KLM, was parked outside', ['FG63 KLM']),
    ('K13', 'Northern Ireland registration KAZ 4412 was recorded by the PSNI.', ['KAZ 4412']),
    ('K13', 'Irish reg 08-WX-1123 on the trailer.', ['08-WX-1123']),
    ('K13', 'Plate No.: BWR-4421', ['BWR-4421']),
    ('K13', 'Driving licence number MORGA753116SM9IJ was checked.', ['MORGA753116SM9IJ']),
    ('K13', 'Driver license number: CA D4412093', ['D4412093']),
    ('K12', 'Applicant DOB- 1955-03-14', ['1955-03-14']),
    ('K15', 'Venmo: @tilly-moss22 for the deposit', ['tilly-moss22']),
    ('K15', 'Skype ID: orla.byrne.law', ['orla.byrne.law']),
    ('K09', 'Filing No. 2021-1188221 at the Department of State (UCC).', ['2021-1188221']),
    ('K09', 'a UCC-1, file number 20-7729911, perfected the security interest', ['20-7729911']),
    ('K08', 'Larchfield Developments Limited (registered in Wales, No. 12099881)', ['12099881']),
    ('K11', 'ABA routing no. 211274450 for the wire.', ['211274450']),
    ('K11', 'Holyfield Savings Bank (account no. 4400128812)', ['4400128812']),
    ('K13', 'Car registration: WR66 PLK', ['WR66 PLK']),
]

NEGATIVE = [
    'The OMB No. 1545-0074 appears at the top of Form 1040.',
    'The textbook (ISBN No. 9780199651234) is cited in the footnote.',
    'The product barcode EAN No. 5012345678900 is on the label.',
    'The patent office granted EP No. 1234567 to the applicant.',
    'The model SKU No. 4412093 was recalled in 2021.',
    'The IMO No. 9321483 vessel was arrested under the Admiralty jurisdiction.',
    'The journal is ISSN No. 1234-5679 and the article DOI No. 10.1000/182.',
    'The impairment was recorded as 125000 in the 2024 accounts.',
    'Revenue was recorded under 40010 in the chart of accounts.',
    'The charity (12000 volunteers) runs the food bank.',
    'Funds raised by the charity: 250000 in total.',
    'The gift aid certificate 2024-25 was filed late.',
    'Her membership certificate (2019/2020) was renewed.',
    'See folio B145 of the trial bundle for the letter.',
    'The witness statement is at folio 10234 of the court file.',
    'The exhibit is at folio AB4412 of the hearing bundle.',
    'The journal entry no. 40012 reversed the accrual.',
    'Docket Entry No. 112 is the scheduling order.',
    'The licence 2024 renewal is due.',
    'The software licence GPL3 governs the code.',
    'The charity SC rule applies to Scottish trusts.',
    'The charity raised 1500000 last year.',
    'Registered charity status was granted in 2019.',
    'The MC-130 aircraft landed at noon.',
    'Our MC-12 form was filed with the court.',
    'Tax map 3 shows the boundary.',
    'The certificate of title 1998 was lost.',
    'Gas Safe registered engineers must carry a card.',
    'The CDL Class A test has 50 questions.',
    'The plate (Texas) design was changed in 2021.',
    'The folio 12 of the will is torn.',
    'Folio 2 of the minute book records the resolution.',
    'The deed was recorded as 1 of 3 copies.',
    'The sale was recorded as a gain of 2500000 in the accounts.',
    'The instrument 2019 amendment applies.',
    'Instrument of transfer dated 2020-01-15 was lodged.',
    'The doc 2024 template is out of date.',
    'Filing No. 3 was rejected by the clerk.',
    'The UCC filing deadline is 20 days.',
    'Account ending balance: 12000',
    'The account, number ending soon, was flagged.',
    'Her Instagram - a big success - grew in 2023.',
    'The Pinterest board (2024) has 300 pins.',
    'Reddit as a platform removed the post.',
    'The DOB field ...... was left blank.',
    'Date of birth ____ (to be completed)',
    'The Licensor (ABC) grants a licence 12345 times per year.',
    'Under Section 3 (CHY) of the Charities Act 2009 the trust registered.',
    'The Herd No. field was empty in the 2024 return.',
    'Entry No. 4 in the register shows the caution.',
]


@pytest.mark.parametrize("kind,text,values", NEW)
def test_new_form_masked_whole(kind, text, values):
    out = masked(text)
    for v in values:
        assert_gone(v, out, text)


@pytest.mark.parametrize("kind,text,values", KEEP_ALIVE)
def test_keep_alive_masked_whole(kind, text, values):
    out = masked(text)
    for v in values:
        assert_gone(v, out, text)


@pytest.mark.parametrize("text", NEGATIVE)
def test_ordinary_text_unchanged(text):
    assert masked(text) == text


# S5: a number is masked whole: a final check letter, the second group of an ear tag, a mixed list of folios.
@pytest.mark.parametrize("text,values", [
    ("Licence number: KT 448120 D is on the file.", ["KT 448120 D"]),
    ("Herd No. UK 512270 400318 (the cow's ear tag).", ["UK 512270 400318"]),
    ("Folios WX20114, WX20115L and 30117F were sold together.", ["WX20114", "WX20115L", "30117F"]),
])
def test_no_piece_left(text, values):
    out = masked(text)
    for v in values:
        assert_gone(v, out, text)


# S4: the canary (detect_candidates with no language) and the round 1 detector keep their round 1 patterns.
# (the engine's patterns hold the no-break space U+00A0 and the en dash U+2013 as characters)
ROUND1_GAP = ("[ \\t\u00a0]*(?:(?P<p>[:#=(\\[|])|(?P<c>,)|(?P<d>[\\-\u2013](?=[ \\t\u00a0]))"
              "|(?P<w>[A-Za-z]+\\.?))")
ROUND1_LIST = "(?:,[ \u00a0]*(?:and[ \u00a0]+)?|[ \u00a0]+and[ \u00a0]+)"


def test_round1_patterns_unchanged():
    assert eid._GAP_TOKEN_RE.pattern == ROUND1_GAP
    assert eid._LIST_SEP_RE.pattern == ROUND1_LIST
    assert "companies" + eid._S + r"house\"" not in eid._LABEL_RE.pattern
    assert eid._V["notary"] == r"(?:\d{2}[A-Z]{2}\d{7}|[A-Z0-9]{0,4}\d{4,10})"
    assert "(?:\\.[ \\t]?){2,80}" not in det._EN_DOB_SEP


FRENCH_CANARY = [
    "DOB .......... 03/07/1975 figure sur le passeport.",
    "Date de naissance ________ 12/03/1981, lieu : Brest.",
    "Licence no. ........ 4412093 ; plaque (Texas) LMK 4412 ; folios DN41188 AND DN41189.",
    "Société Kervalec Ltd (incorporated in Scotland (SC612345)) ; NIC100842 ; CHY 21455.",
]


@pytest.mark.parametrize("text", FRENCH_CANARY)
def test_canary_gets_no_round2_candidate(text):
    from ragbase_shield.engine import detectors_en_ids_r2 as r2

    names = {c.detector for c in det.detect_candidates(text, lang=None)}
    assert "en_charity_no" not in names and "en_reg_bracket" not in names, names
    r2_spans = set()
    for f in tuple(r2.DETECTORS_EN_IDS_R2) + (eid.find_en_labelled_ids_r2,):
        r2_spans |= {(c.start, c.end) for c in f(text)}
    canary = {(c.start, c.end) for c in det.detect_candidates(text, lang=None)}
    r1_spans = {(c.start, c.end) for f in det.DETECTORS if getattr(f, "canary", True) for c in f(text)}
    assert canary == r1_spans
    assert not (r2_spans - r1_spans) & canary


def test_french_dob_leader_scan_is_the_round1_scan():
    text = FRENCH_CANARY[0]
    spans = [s for s in Masker(MemoryStore(locale="fr"), locale="fr", language="fr", use_ner=False).scan(text)
             if s.kind == "BIRTHDATE"]
    assert spans == []
    assert masked(text, "fr") == text
