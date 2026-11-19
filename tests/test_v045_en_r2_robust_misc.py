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
