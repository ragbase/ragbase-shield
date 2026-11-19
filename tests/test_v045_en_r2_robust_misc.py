"""0.4.5 round 2, group "robust": the random synthetic test (the rule it depends on). Invented values."""
from ragbase_shield.engine import Masker, MemoryStore


def test_short_fake_surname_is_not_reported_as_altered_by_design():
    # Masker.synthetic_altered reads only fake name words of 6 letters or more: a 5-letter fake surname one
    # letter away is never counted (the test of test_v02_synthetic.py now draws a long fake surname)
    st = MemoryStore()
    m = Masker(st, use_ner=False, replacement="synthetic")
    m.mask("Madame Clémence MORVANDIAU signe.")
    for _ in range(200):
        fake = st.synthetic("PERSONNE_A").split()[-1]
        if len(fake) == 5:
            break
        st = MemoryStore()
        m = Masker(st, use_ner=False, replacement="synthetic")
        m.mask("Madame Clémence MORVANDIAU signe.")
    else:
        return  # the pool drew no 5-letter surname in 200 tries: nothing to check
    altered = fake.title()[:-1] + ("z" if fake.lower().endswith("x") else "x")
    assert m.synthetic_altered(f"Monsieur {altered} répond.") == 0


def test_two_fake_persons_never_share_a_name_through_a_short_form():
    # the real cause of the random failure of test_v02_synthetic (1 run in about 20,000): fake A "Flore ..." and fake
    # B "Florence ...": the restore reads "Flore" as the short form of fake B too. A fake whose given name is a short
    # form of another fake's given name (or the reverse) is now a collision, and is drawn again.
    from ragbase_shield.engine import synthetic as syn

    st = MemoryStore()
    m = Masker(st, use_ner=False, replacement="synthetic")
    m.mask("Madame Clémence MORVANDIAU signe avec Monsieur Paul ESTRAGON.")
    s = m.synthesizer()
    ents = {e.code: e for e in st.all()}
    a, b = ents["PERSONNE_A"], ents["PERSONNE_B"]
    s._remember(a.code, "Florence HENNEQUIN")
    idx = s._index()
    why = s._collides(b, "Flore BACHELOT", idx)
    assert why is not None and "short form" in why
    s._remember(a.code, "Flore HENNEQUIN")
    why = s._collides(b, "Florence BACHELOT", s._index())
    assert why is not None and "short form" in why
    assert s._collides(b, "Gaspard BACHELOT", s._index()) is None
    assert syn.Synthesizer  # the module is the engine's own
