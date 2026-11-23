"""v0.4.5 round 2 repair (review "law_french", S1, S3, S4, S6, S7): more of the law stays readable.

S3: a court named with its seat, for any town (HMCTS and Scottish Courts naming form). S4: offices of state and
of the bench after "Lord" and "Lady". S6: citation forms (the Lloyd's reports, nominate reports with "&", "In the
matter of", "R (on the application of X) v", the Bluebook words "Code Ann.", "Fed. Reg.", "D. Del."). S7: statutes
named "... Law", public guidelines and the standard form contract families. S1: a company party of a published
case stays readable with the rest of the citation ("ex p <applicant> Ltd", the Irish form "cpt", a party named
again in a legal eponym). The cases, courts and statutes are public; every person and company of a file is
invented.
"""
from __future__ import annotations

import pytest

from ragbase_shield.engine import Masker, MemoryStore
from ragbase_shield.engine import locale as lc


def _mask(text: str, locale: str = "en") -> str:
    return Masker(MemoryStore(locale=locale), locale=locale, use_ner=False).mask(text).text


@pytest.mark.parametrize("text", [
    "The claim was issued in the County Court at Northampton.\n",
    "He was tried in the Crown Court at Lewes and the Crown Court at Snaresbrook.\n",
    "The Sheriff Court at Dumfries and the Magistrates' Court at Westminster agreed.\n",
    "The Crown Court at Laganside sat. The Family Court at Stoke on Trent made the order.\n",
    "The Lord Chief Justice gave judgment. The Lady Chief Justice agreed.\n",
    "The case went to the Lord Ordinary. The Lord President and the Lord Justice Clerk sat.\n",
    "The Lord Advocate appeared. The Lord Chancellor signed. The Lord Mayor opened the hall.\n",
    "Rent is due on Lady Day, Midsummer Day, Michaelmas and Christmas Day.\n",
    "Mareva Compania Naviera SA v International Bulkcarriers SA [1975] 2 Lloyd's Rep 509 applies.\n",
    "Taylor v Caldwell (1863) 3 B & S 826 is the leading case.\n",
    "In the matter of Anderson (A Child) [2015] EWCA Civ 9 the court agreed.\n",
    "R (on the application of Gina Miller) v Secretary of State for Exiting the European Union [2017] UKSC 5.\n",
    "See Va. Code Ann. § 8.01-243 and Ga. Code Ann. § 9-3-33.\n",
    "See 85 Fed. Reg. 12345 and D. Del. LR 7.1.1.\n",
    "R v Secretary of State for Transport, ex p Factortame Ltd (No 2) [1991] 1 AC 603.\n",
    "Aer Rianta cpt v Ryanair Ltd [2001] 4 IR 607.\n",
    "Revlon, Inc. v. MacAndrews & Forbes Holdings, Inc., 506 A.2d 173 (Del. 1986) sets the Revlon duties.\n",
    "The claim is under the Unfair Competition Law. The Rent Stabilization Law applies.\n",
    "The Scaffold Law was pleaded. See the Judicial College Guidelines and the UNCITRAL Model Law.\n",
    "The contract is the JCT Design and Build 2016 form.\n",
    "The NEC4 Engineering and Construction Contract applies.\n",
])
def test_the_law_stays_readable(text):
    assert _mask(text) == text


def test_a_judge_named_after_the_office_is_still_masked():
    out = _mask("Lord Justice Hartsell gave the lead judgment. Lady Brackenthwaite agreed. "
                "The Lord Chief Justice, Lord Thistlewood, dissented.\n")
    assert "Hartsell" not in out and "Brackenthwaite" not in out and "Thistlewood" not in out
    assert "Lord Chief Justice" in out


def test_a_person_of_the_file_next_to_a_court_seat_is_still_masked():
    out = _mask("Mr Ansgar Thistlewood was tried in the Crown Court at Lewes. Mr Thistlewood appealed.\n")
    assert "Thistlewood" not in out and "Crown Court at Lewes" in out


@pytest.mark.parametrize("text", [
    "We act for the Hartsell Law Firm.", "Under the Brackenthwaite Rules the fee is fixed.",
    "See the Ottilie Guidelines.", "The Thistlewood Law Group signed.",
])
def test_a_name_before_the_head_word_is_no_public_text(text):
    assert lc._instrument_spans(text, lc.bundle("en")) == []


def test_the_client_own_case_is_still_masked():
    out = _mask("We act for Garroway Looms Ltd. In Brackley v Garroway Looms Ltd our client was sued. "
                "Garroway Looms Ltd denies the claim.\n")
    assert "Garroway" not in out


def test_french_text_is_not_touched():
    text = "La Cour d'appel de Lyon a statué. Voir le Code civil et la loi du 6 juillet 1989.\n"
    assert _mask(text, "fr") == text
