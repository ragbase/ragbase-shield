"""v0.4.5 round 2, English person names: the French guard.

Every rule of ``en_people_r2`` runs only for a text read as English (``Masker._detect``, ``lang == "en"``), and the
Gaelic split of ``names._split_person`` moves a particle only for shapes French never writes. These tests make each
round 2 function fail loudly if a French text ever reaches it, and check the split on French names. Invented data
only.
"""
from __future__ import annotations

import pytest

from ragbase_shield.engine import Masker, MemoryStore
from ragbase_shield.engine import en_people_r2 as enr2
from ragbase_shield.engine import names as nm

_FUNCS = ("legal_name_spans", "legal_name_intervals", "gaelic_names", "dotted_initial_names", "label_names",
          "rank_names", "staff_initials", "given_alone_mentions", "casual_extra_names", "slash_pair_names",
          "addressed_first_names")

FRENCH = [
    "Présents : ZRT (associé), VNQ (stagiaire)\nZRT a expliqué le dossier. VNQ a pris des notes.\n",
    "Rédigé par : ZRT\nActions :\n- VNQ : relancer le notaire\nZRT 12/03/2026 (1,5 h)\nN/Réf : ZRT/abc\n",
    "Relevé du 02/05/2026 DD Loyer 750,00 EUR\nAudience CMC le 14/09/2026, dite affaire Denton.\n",
    "Le tribunal de D.C. Circuit n'a rien à voir. M. P. van Oosterwyk et Mme Nic a' Ghobhainn sont témoins.\n",
    "Monsieur J.-P. Martin et Mme A. Dubois ont signé. M. Jean Mac Mahon était présent.\n",
    "Nom : Durand\nPrénom : Camille\nEnfants ........ Léa\nSignature : J. Lefèvre\n",
    "Le Brigadier Moreau et l'Inspecteur Girard ont dressé le procès-verbal le 3 mars 2025.\n",
    "Le codicille du 2 mai 2019 et l'offre Calderbank ne s'appliquent pas en droit français.\n",
    "salut camille, dis à hazel que je rappelle demain. bisous\n",
]


@pytest.mark.parametrize("text", FRENCH)
def test_french_text_never_reaches_round_2_rules(monkeypatch, text):
    def boom(*a, **k):
        raise AssertionError("an English round 2 rule ran on a French text")

    for f in _FUNCS:
        monkeypatch.setattr(enr2, f, boom)
    m = Masker(MemoryStore(locale="fr"), locale="fr", use_ner=False)
    m.mask(text)


@pytest.mark.parametrize("value", ["Jean Mac Mahon", "Marie Le Goff", "Anne de La Tour", "Pierre-Yves O'Neill",
                                   "Jean-Marie Na Lan", "Lucie An Thi"])
def test_gaelic_split_leaves_french_names_alone(value):
    firsts, _nicks, surname = nm._split_person_impl(value)
    assert nm._gaelic_surname_start(firsts, surname) == (firsts, surname)


def test_gaelic_split_moves_only_gaelic_shapes():
    assert nm.split_person("Torcuil Mac an tSealgair") == (["Torcuil"], ["Mac", "an", "tSealgair"])
    assert nm.split_person("Lorcán Mac Giolla Chríost") == (["Lorcán"], ["Mac", "Giolla", "Chríost"])
