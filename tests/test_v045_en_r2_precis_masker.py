"""0.4.5 round 2, group "precis": Masker-level checks that do not import the new module, so they fail on the round 1
engine by behaviour (a legal word masked, a qualification lost), not by an import error. A fake model stands in
for the real one. French texts keep the 0.4.4 behaviour (the filter runs on English text only). Invented data
only."""
from __future__ import annotations

from ragbase_shield.engine import Masker, MemoryStore
from ragbase_shield.engine import ner as nr


class _Backend:
    name = "callable:r2precis-masker"

    def __init__(self, finds):
        self.finds = list(finds)
        self.labels = {"company": "ORG", "person": "PERSON"}
        self.thresholds = {label: 0.4 for label in self.labels}

    def predict(self, chunks):
        out = []
        for ch in chunks:
            spans = []
            for surface, label, score in self.finds:
                i = ch.find(surface)
                while i >= 0:
                    spans.append(nr.NerSpan(i, i + len(surface), label, score))
                    i = ch.find(surface, i + 1)
            out.append(spans)
        return out


def _masker(finds, locale="en"):
    st = MemoryStore(locale=locale)
    if locale == "en":
        m = Masker(st, locale="en", language="en", use_ner=False)
    else:
        m = Masker(st, locale=locale, use_ner=False)
    m.use_ner = True
    m._backend = _Backend(finds)
    m._backend_tried = True
    return m


def test_appellate_caption_roles_stay_readable_in_every_document():
    m = _masker([("Plaintiff-Appellee", "company", 0.8), ("Saffron Delacourt-Ives", "person", 0.95)])
    r1 = m.mask("Plaintiff-Appellee Saffron Delacourt-Ives files this brief. Plaintiff-Appellee asks for costs.")
    assert r1.text.count("Plaintiff-Appellee") == 2, r1.text
    assert "Saffron" not in r1.text, r1.text
    m._backend = _Backend([])
    r2 = m.mask("Reply of Plaintiff-Appellee, served on 2 June.")
    assert "Plaintiff-Appellee" in r2.text, r2.text


def test_criminal_and_insolvency_labels_stay_readable():
    m = _masker([("Prosecution", "company", 0.8), ("Joint Liquidators", "company", 0.8),
                 ("Ambrose Tellwright", "person", 0.95)])
    r = m.mask("The Prosecution relies on the report of the Joint Liquidators about Ambrose Tellwright.")
    assert "The Prosecution" in r.text and "Joint Liquidators" in r.text, r.text
    assert "Ambrose" not in r.text, r.text


def test_rule_citations_of_the_us_and_scotland_stay_readable():
    m = _masker([("CPLR", "company", 0.7), ("Sederunt", "company", 0.7), ("Torvald Quennick", "person", 0.95)])
    r = m.mask("CPLR 3213 and the Act of Sederunt (Summary Applications) 1999 were cited by Torvald Quennick.")
    assert "CPLR 3213" in r.text and "Act of Sederunt (Summary Applications) 1999" in r.text, r.text
    assert "Torvald" not in r.text, r.text


def test_court_division_words_stay_readable():
    m = _masker([("King's Bench", "company", 0.8), ("Mercantile", "company", 0.8), ("Ysolt Penmarric", "person", 0.95)])
    r = m.mask("Our King's Bench and Mercantile teams act for Ysolt Penmarric.")
    assert "King's Bench" in r.text and "Mercantile" in r.text, r.text
    assert "Ysolt" not in r.text, r.text


def test_honours_stay_readable_after_the_masked_name():
    m = _masker([("Dame Philippa Orrell DBE", "person", 0.95)])
    r = m.mask("The award was made by Dame Philippa Orrell DBE in 2024.")
    assert "Orrell" not in r.text and "DBE" in r.text, r.text


def test_a_name_in_capitals_is_masked_whole():
    m = _masker([("BEATRIX OKONJO CPA", "person", 0.95)])
    r = m.mask("REPORT OF BEATRIX OKONJO CPA\nThe report follows.")
    assert "OKONJO" not in r.text, r.text


def test_french_text_keeps_the_old_behaviour():
    # the English filter never runs on French text: a model find on a French role word stays what 0.4.4 made of
    # it (an English role word inside French text is not kept clear by this group), and the real names are masked
    m = _masker([("Appellees", "company", 0.8), ("Gwenola Prigent", "person", 0.95)], locale="fr")
    r = m.mask("Les Appellees américains, selon Me Gwenola Prigent, ne sont pas des parties françaises.")
    assert "Gwenola" not in r.text, r.text
    assert "Appellees" not in r.text, r.text


def test_french_court_text_with_english_rule_words_is_unchanged():
    m = _masker([("Practice Direction", "company", 0.8), ("Erwan Kerdoncuff", "person", 0.95)], locale="fr")
    r = m.mask("La Practice Direction 57AD ne s'applique pas devant le tribunal ; M. Erwan Kerdoncuff le sait.")
    assert "Erwan" not in r.text, r.text
    assert "Practice Direction" not in r.text, r.text


def test_statutory_instrument_number_and_public_body_stay_readable_with_the_model():
    # repair of round 2 (review "law_french", S2): the model read them as a company and as a number of the file
    m = _masker([("Workplace Relations Commission", "company", 0.9), ("SI 2016/1024", "company", 0.9),
                 ("Ansgar Thistlewood", "person", 0.95)])
    r = m.mask("Ansgar Thistlewood complained to the Workplace Relations Commission under SI 2016/1024.")
    assert "Workplace Relations Commission" in r.text and "SI 2016/1024" in r.text, r.text
    assert "Thistlewood" not in r.text, r.text


def test_a_private_body_found_by_the_model_is_still_masked():
    m = _masker([("Brackenthwaite Housing Board", "company", 0.9)])
    r = m.mask("The landlord is Brackenthwaite Housing Board, which served the notice.")
    assert "Brackenthwaite" not in r.text, r.text


def test_french_text_keeps_a_model_find_of_a_public_body():
    m = _masker([("Workplace Relations Commission", "company", 0.9)], locale="fr")
    r = m.mask("La société a saisi la Workplace Relations Commission le 3 mai 2026 à Dublin.")
    base = _masker([("Workplace Relations Commission", "company", 0.9)], locale="fr")
    assert r.text == base.mask("La société a saisi la Workplace Relations Commission le 3 mai 2026 à Dublin.").text


def test_a_set_of_chambers_is_masked_whole_when_the_model_reads_only_its_head():
    # repair of round 2 (review "law_french", B1): 0.4.4 gave "Property COMPANY_B", a half mask
    m = _masker([("Chambers", "company", 0.9)])
    r = m.mask("Property Chambers did not reply to our letter. He left Employment Chambers last year.")
    assert "Property" not in r.text and "Employment" not in r.text and "Chambers" not in r.text, r.text
    m = _masker([("Crown Office Chambers", "company", 0.9)])
    r = m.mask("Counsel from Crown Office Chambers appeared before the Technology and Construction Court.")
    assert "Crown Office" not in r.text and "Technology and Construction Court" in r.text, r.text


def test_a_judge_in_chambers_is_not_a_set():
    m = _masker([("Chambers", "company", 0.9)])
    text = "The judge heard the application in chambers. In Chambers the order was varied."
    assert m.mask(text).text == text
