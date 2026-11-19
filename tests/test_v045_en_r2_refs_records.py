"""0.4.5 round 2 (refs, K10): file, claim, order, escrow, loan and record references after a cue are masked whole.
Invented values only.

Rule: a record noun of English business practice (order, escrow, loan, policy, claim, crash, accident, incident,
caveat, booking, reservation, confirmation, tracking, transaction, MRN / medical record) followed by a number
marker, a colon, dot leaders, or (for order, escrow, loan, policy, claim) directly by a value with a reference
shape. The whole token of letter and digit groups is one value. Public orders ("Executive Order No. 14117") and
rule numbers stay readable.
"""
from __future__ import annotations

import pytest

from ragbase_shield.engine import Masker, MemoryStore
from ragbase_shield.engine import detectors as det


def masked(text: str, lang: str = "en") -> str:
    return Masker(MemoryStore(locale=lang), locale=lang, language=lang, use_ner=False).mask(text).text


@pytest.mark.parametrize("text, value", [
    ("Subject: RE: Order KQT-2711-440218 / payoff demand", "KQT-2711-440218"),
    ("Subject: Escrow WBE-27-01188-RT - post closing", "WBE-27-01188-RT"),
    ("Order No.: KQT-2711-440218 | Title Officer: see below", "KQT-2711-440218"),
    ("ESCROW NO. WBE-27-01188-RT", "WBE-27-01188-RT"),
    ("The deputy's report (Crash ID 31440729) cites the other driver.", "31440729"),
    ("PIP claim QLM-27-55120 is open with the carrier.", "QLM-27-55120"),
    ("Hospital MRN ........... 00441902", "00441902"),
    ("Medical record no. 7741-0092 was sent.", "7741-0092"),
    ("She lodged a caveat (caveat no. 2027/PB/0412) in the registry.", "2027/PB/0412"),
    ("Caveator (no. 2027/PB/0412): her brother.", "2027/PB/0412"),
    ("The equipment loan (loan GCAP-21-70415) is secured on the stock.", "GCAP-21-70415"),
    ("Loan No. 8812047731 is in arrears.", "8812047731"),
    ("Policy No.: HOX-4471-0098 renews in June.", "HOX-4471-0098"),
    ("Incident number: INC-2027-004418 was logged.", "INC-2027-004418"),
    ("Booking ref: QX7731 and booking no. 55120-AB were cancelled.", "55120-AB"),
    ("Tracking #: 1Z99A0770312447 shows delivery.", "1Z99A0770312447"),
])
def test_reference_is_masked_whole(text, value):
    out = masked(text)
    assert value not in out
    for part in value.replace("/", "-").split("-"):
        if sum(c.isdigit() for c in part) >= 2:
            assert part not in out, out


@pytest.mark.parametrize("text", [
    "Executive Order No. 14117 and General Order No. 2026-03 apply.",
    "Standing Order 2026-0412 of the court governs e-filing.",
    "Order 14 of the Rules of the Court of Judicature (NI) applies.",
    "The order was made on 12 March 2026 and the claim was struck out.",
    "The claim is worth 2,500 units and the policy runs to 2027.",
    "The loan of $250,000 was repaid in 2019-2020.",
    "Under the order 2026 the judge sat alone.",
    "Rule 1.442 governs proposals; see the policy at section 12.3.4.",
    "The escrow closed on 5/29/2026 and the order 1234 units were shipped.",
])
def test_ordinary_text_and_public_orders_stay_readable(text):
    assert masked(text) == text


def test_french_text_never_runs_the_reference_rule():
    text = "Commande n° KQT-2711-440218 et prêt n° 8812047731 de Mme Odile Ferrand."
    cands = [c for c in det.detect_candidates(text, lang="fr") if c.detector == "en_ref_label"]
    assert cands == []


def test_long_text_with_many_cues_is_fast():
    import time
    text = ("order escrow loan policy claim caveat (no. MRN ...... " * 2000) + "end."
    t = time.perf_counter()
    masked(text)
    assert time.perf_counter() - t < 5.0
