"""v0.4.5 round 2 repair (review "general_speed_diff", B1): the faster scans give the same matches as the plain
scans. Each pair (pattern, first strings) used with ``normalize.finditer_at`` is checked on texts that hold every
first string in many surroundings; the eponym search and the one-word prose test are checked against the plain
forms they replace. Invented data only.
"""
from __future__ import annotations

import random

from ragbase_shield.engine import en_people as enp
from ragbase_shield.engine import en_people_r2 as enr2
from ragbase_shield.engine import locale as lc
from ragbase_shield.engine.normalize import finditer_at

PAIRS = [
    (lc._COURT_AT_RE, lc._COURT_AT_FIRSTS),
    (lc._BLUEBOOK_WORDS_RE, lc._BLUEBOOK_FIRSTS),
    (lc._PERSON_TITLE_RE, lc._PERSON_TITLE_FIRSTS),
    (lc._TITLE_THEN_WORD_RE, lc._TITLE_FIRSTS),
    (lc._PROC_RE, lc._PROC_FIRSTS),
    (enr2._GA_RE, enr2._GA_FIRSTS),
    (enr2._RANK_RE, enr2._RANK_FIRSTS),
    (enr2._INITIALS_NAME_RE, enr2._INITIAL_FIRSTS),
]
WORDS = ["Mr", "Mrs", "Ms", "Mx", "Miss", "Dr", "Sir", "Dame", "Lord", "Lady", "In re", "IN RE", "In the Matter of",
         "Matter of", "Ex parte", "Re", "Ó", "Ní", "Uí", "Mhic", "Bean Uí", "Bean Mhic", "Mac", "Mag", "Mc", "Nic",
         "Ua", "Deputy", "Trooper", "Inspector", "Chief Inspector", "Superintendent", "Chief Superintendent",
         "Constable", "Chief Constable", "Commander", "Sheriff", "Undersheriff", "Marshal", "Deputy Marshal",
         "Investigator", "Special Agent", "Police Constable", "Detective Constable", "Detective Sergeant",
         "Detective Inspector", "PC 4127", "PC", "DC", "DS", "DI", "DCI", "PCSO", "Tpr.", "Insp.", "Supt", "Dep.",
         "T.", "K.L.", "A. B. C.", "an", "na", "a'", "Giolla", "tSealgair", "Brackenthwaite", "Hartsell", "van",
         "de", "Orla", "the", "and", "of", "v", "Co.", "Ltd", "4471", "x", "McHartsell", "MacBrack", "O'Hartsell",
         "County Court at", "Crown Courts at", "Magistrates' Court at", "Sheriff Court at", "Leeds", "upon", "Tyne",
         "Fed. Reg.", "Code Ann.", "Stat. Ann.", "Rev. Stat. Ann.", "D. Del.", "E.D. Va.", "N.D.Cal.", "Del. Ch.",
         "Lloyd's Rep", "Lloyd’s Rep IR", "Lloyd's List LR", "LTD.", "Fee earner:", "From:", "Prepared by", "ZW",
         "QJT", "Attending:", "cc:", "Partner -", "1.", "- "]
GLUE = [" ", " ", " ", "  ", "\t", "\n", ", ", ". ", ".", "-", "'", " ", "", "(", ") ", ": "]


def _texts():
    r = random.Random(20261123)
    out = []
    for _ in range(40):
        out.append("".join(r.choice(WORDS) + r.choice(GLUE) for _ in range(900)))
    out.append("")
    out.append("plain words with no capital at all, only prose and 12 numbers.\n" * 50)
    out.append("Mr " * 4000)  # dense: the helper falls back to the plain scan
    return out


def test_finditer_at_gives_the_matches_of_finditer():
    for rx, firsts in PAIRS:
        for t in _texts():
            want = [(m.start(), m.end(), m.groups()) for m in rx.finditer(t)]
            got = [(m.start(), m.end(), m.groups()) for m in finditer_at(rx, t, firsts)]
            assert got == want, (rx.pattern[:60], t[:80])


def test_eponym_search_gives_the_matches_of_the_pattern():
    r = random.Random(7)
    strong, weak = enr2._eponyms()
    names = [*strong, *weak, *enr2._TERM_DAYS, *enr2._QUARTER_DAY_PHRASES, *enr2._LAW_TERMS]
    tails = ["", "'s", "s", "-x", " order", " Term", " test", " sittings", " hearing", " plea", " tables"]
    for _ in range(6):
        t = "".join(r.choice(names) + r.choice(tails) + r.choice(GLUE) for _ in range(3000))
        want = [(m.start(), m.end(), m.lastgroup) for m in enr2._eponym_re().finditer(t)]
        got = [(m.start(), m.end(), m.lastgroup) for m in enr2._eponym_matches(t)]
        assert got == want


def test_one_word_prose_test_gives_the_answer_of_the_full_pass():
    r = random.Random(11)
    words = ["base", "rate", "chase", "marsh", "wells", "loop", "trail", "lead", "tier", "depot", "ward", "x"]
    glue = [" ", " ", ". ", ", ", "@", "/", ".", "\n", "\n\n", "-", "'", "_"]
    for _ in range(60):
        t = "".join(r.choice(words + [w.capitalize() for w in words]) + r.choice(glue) for _ in range(400))
        zones = enp._casual_zones_impl(t)
        full = enp._prose_words(t, zones)
        for many in (False, True):
            seen: dict = {}
            if many:  # more words than the one-by-one limit: the full pass answers
                for k in range(enp._ONE_WORD_MAX + 2):
                    enp._prose_word_in(t, f"zz{k}", seen)
            for w in words:
                assert enp._prose_word_in(t, w, seen) == (w in full), (w, t[:60])


# --- shared detectors (French and English): the stem-driven scans and the cheap gates of the second speed batch

def _fr_en_texts():
    from ragbase_shield.engine import detectors as det
    from ragbase_shield.engine import detectors_ids as dids

    r = random.Random(20261124)
    words = ["passeport", "Passeport", "PASSEPORT", "carte nationale d'identité", "carte d’identite", "CNI", "cni",
             "pièce d'identité", "PIECE D'IDENTITE", "titre de séjour", "permis de conduire", "permis n°",
             "numéro fiscal", "identifiant fiscal", "SPI", "n° fiscal", "no  fiscal", "piano fiscal",
             "numéro d'allocataire", "numero client", "numéro de contrat", "numéro de police", "police d'assurance",
             "numéro adhérent", "code de vérification", "Code  de Verification", "numéro de gestion",
             "n° de gestion", "No. de gestion", "suggestion", "verification", "né", "Née", "NÉE", "NEES", "né(e)",
             "born", "Born", "childbirth", "date de naissance", "connaissance", "Birth", "DDN", "DOB", "NEGLIGENCE",
             "employee", "Employees", "EMP", "staff", "account", "Accounts", "acct", "a/c", "401(k)", "plan",
             "policy", "member", "client", "card", "IRA", "compte", "police", "matricule", "exempt", "Miranda",
             "12AB34567", "2019 B 12345", "AB12CD34", "4471", "88-10.123", "X 21-12.345", "1234-A-B7C-12345",
             "DBVX-V-B7F-ABCDE", "192.168.1.20", "1.2.3", "10.0.0.1.5", "fe80::1ff:fe23:4567:890a", "10:30:00",
             "::1", "the", "of", "and", "Leeds", "x" * 170, "y-" * 90, "ı", "ſ",
             "rue", "Rue", "RUE", "true", "avenue", "av.", "Bd", "bd.", "boulevard", "place", "pl.", "allée", "ALLEE",
             "impasse", "chemin", "ch.", "quai", "route", "rte", "cours", "course", "square", "passage", "lieu-dit",
             "lieu dit", "résidence", "Res.", "villa", "village", "cité", "cited", "hameau", "rond-point", "faubourg",
             "fbg", "montée", "close", "clos", "domaine", "chaussée", "ruelle", "voie", "zone industrielle",
             "zone d'activités", "parc d’activité", "parcel", "ZA", "ZI", "ZAC", "ZAL", "x/rue", "sous-place"]
    glue = [" ", " ", " ", "  ", "\t", "\n", ": ", " : ", ", ", ". ", "-", "/", "", "(", ") "]
    out = []
    for k in range(60):
        pool = words if k % 4 else [w for w in words if w not in ("ı", "ſ")]
        out.append("".join(r.choice(pool) + r.choice(glue) for _ in range(500)))
    return det, dids, out


def test_stem_scans_of_the_shared_detectors_give_the_matches_of_the_patterns():
    det, dids, texts = _fr_en_texts()
    for t in texts:
        if det._plain_case(t):
            low = t.lower()
            stems = det._ID_KEYWORD_STEMS + (("n°", "no") if "fiscal" in low else ())
            got = [(m.start(), m.end()) for m in det._scan_at_stems(det._ID_KEYWORD_RE, t, stems, ("CNI", "SPI"))]
            assert got == [(m.start(), m.end()) for m in det._ID_KEYWORD_RE.finditer(t)]
            got = [(m.start(), m.end()) for m in det._scan_at_stems(det._BIRTH_WORD_RE, t, ("naissance", "birth"),
                                                                    det._BIRTH_WORD_CASED)]
            assert got == [(m.start(), m.end()) for m in det._BIRTH_WORD_RE.finditer(t)]
            assert [(m.start(), m.end()) for m in det._voie_matches(t)] == \
                [(m.start(), m.end()) for m in det._VOIE_RE.finditer(t)]
            got = [(m.start(), m.end(), m.lastgroup) for m in det._scan_at_stems(dids._LABEL_RE, t, dids._LABEL_STEMS)]
            assert got == [(m.start(), m.end(), m.lastgroup) for m in dids._LABEL_RE.finditer(t)]


def test_gates_of_the_shared_detectors_are_necessary_conditions():
    det, _dids, texts = _fr_en_texts()
    for t in texts:
        low = t.lower()
        if det._plain_case(t):
            if det._VERIF_RE.search(t):
                assert "rification" in low
            if det._GESTION_RE.search(t):
                assert "gestion" in low
        if det._IPV4_RE.search(t):
            assert det._IPV4_GATE_RE.search(t)
        if det._IPV6_RE.search(t):
            assert det._IPV6_GATE_RE.search(t)
        if det._POURVOI_RE.search(t):
            assert det._POURVOI_GATE_RE.search(t)
        if det._PORTALIS_RE.search(t):
            assert det._PORTALIS_GATE_RE.search(t)
        if det._LONG_RUN_RE.search(t):
            assert any(len(w) >= 160 for w in t.split())
        blanked = det._LONG_RUN_RE.sub(lambda m: "\x00" * (m.end() - m.start()), t)
        assert det.blank_long_runs(t) == blanked


def test_digit_run_scans_give_the_matches_of_the_patterns():
    from ragbase_shield.engine import detectors as det
    from ragbase_shield.engine import detectors_en_ids_r2 as r2
    from ragbase_shield.engine import detectors_ids as dids

    pairs = [
        (det._PHONE_FR_RE, (0,), ("+",)), (det._PHONE_INTL_RE, (), ("+",)), (det._IBAN_START_RE, (2,), ()),
        (det._NIR_RE, (0,), ()), (det._EUID_RE, (2,), ()), (det._SIREN_RE, (0,), ()), (det._SIRET_RE, (0,), ()),
        (det._VAT_EU_RE, (), det._VAT_EU_MARKS), (det._CARD_RE, (0,), ()), (det._PLATE_RE, (2, 3), ()),
        (det._PLATE_OLD_RE, (0,), ()), (det._BP_RE, (), ("BP", "B.P", "CS", "TSA")), (det._HANDLE_RE, (), ("@",)),
        (det._NANP_RE, (0,), ("+", "(")), (det._NANP_BARE_RE, (0,), ()), (det._UK_PHONE_RE, (0,), ("+", "(")),
        (det._NINO_RE, (2, 3), ()), (det._EIRCODE_RE, (1,), ()), (det._SSN_RE, (0,), ()),
        (det._SSN_BARE_RE, (0,), ()), (r2._DVLA_RE, (2,), ()), (r2._ACAS_RE, (1, 2), ()),
        (dids._STREET_RE, (0,), ()),
    ]
    r = random.Random(20261125)
    parts = ["01 23 45 67 89", "+33 6 12 34 56 78", "0033 1 23 45 67 89", "+44 20 7946 0958", "(0)20 7946 0958",
             "020 7946 0958", "07700 900123", "(415) 555-0134", "415-555-0134 x204", "+1 415 555 0134", "4155550134",
             "FR76 3000 6000 0112 3456 7890 189", "fr7630006000011234567890189", "GB29 NWBK 6016 1331 9268 19",
             "1 84 12 75 123 456 78", "2 99 05 2A 123 456 cle 12", "FR1234.552100554", "552 100 554", "552100554",
             "552 100 554 00013", "55210055400013", "BE 0123.456.789", "DE123456789", "IE1234567T", "ATU12345678",
             "4111 1111 1111 1111", "4111111111111111", "3782 822463 10005", "AB-123-CD", "AB 123 CD", "AB123CD",
             "1234 AB 75", "123 ABC 2A", "BP 123", "B.P. 4567", "CS 12345", "TSA 12345", "@fen_walker", "a@b.co",
             "QQ 12 34 56 C", "QQ123456C", "AB-12-34-56-D", "A65 F4E2", "D6W 1234", "D02 X285", "123-45-6789",
             "123 45 6789", "123456789", "BK19 TXP", "AB51 CDE", "R612345/26/44", "MU123456/27/01",
             "742 Evergreen Terrace", "12 North Main Street", "5-7 Quay Road", "No. 4", "x", "the", "Ltd", "(", "+",
             "2026", "12/03/2026", "£1,250.00", "s 12(3)", "٣12 AB 34", "١٢٣"]
    glue = [" ", " ", "  ", "\n", ", ", ". ", ": ", "-", "/", "", "(", ")", " ", "#", "$"]
    for k in range(80):
        pool = parts if k % 5 == 0 else parts[:-2]  # every fifth text holds digits that are not 0 to 9
        t = "".join(r.choice(pool) + r.choice(glue) for _ in range(400))
        for rx, back, marks in pairs:
            want = [(m.start(), m.end()) for m in rx.finditer(t)]
            got = [(m.start(), m.end()) for m in det._scan_at_digit_runs(rx, t, back, marks)]
            assert got == want, (rx.pattern[:50], k)
        if det._LEI_RE.search(t) or det._CONCAT_RE.search(t):
            assert det._max_token_len(t) >= 20
        if det._PO_BOX_RE.search(t):
            assert "ox" in t.lower()
        want = [(m.start(), m.end()) for m in det._URL_RE.finditer(t)]
        if det._plain_case(t):
            assert [(m.start(), m.end()) for m in det._scan_at_stems(det._URL_RE, t, ("http", "www."))] == want
        det.drop_scan_memos()


def test_slot_scan_and_initials_scan_give_the_matches_of_the_patterns():
    for t in _texts():
        want = [(m.start(), m.end(), m.lastgroup) for m in enr2._SLOT_RE.finditer(t)]
        got = [(m.start(), m.end(), m.lastgroup) for m in enr2._slot_matches(t)]
        assert got == want, t[:80]
    persons = enp.people([("Zenobia Whitlock", None, False), ("Quentin J. Thistlewood", None, False),
                          ("Mr Ansgar Hartsell", None, False)])
    text = ("Fee earner: ZW\nQJT said so. ZW and QJT attended; AH (partner) was absent. XZW, ZWX, ZW1 and Z.W. are "
            "other things. The EU and the UK agreed. 12/03/2026 ZW 0.5 Email to client.\n") * 30
    a = enp.initials_mentions(text, persons, base_context=lambda t, s, e: False)
    assert a and all(text[s:e] in ("ZW", "QJT", "AH") for s, e, _p in a)
