from decimal import Decimal as D

import pytest

from carbitrage.enchere import FraisSalle, Lot, enchere_max
from carbitrage.enchere.calcul import marge

FRAIS = FraisSalle(pourcentage=D("0.12"), fixes=D("250"), transport=D("250"))


@pytest.mark.parametrize("tva_sur_marge", [True, False])
def test_enchere_max_garde_la_marge_visee(tva_sur_marge):
    a = enchere_max(D("20000"), D("2000"), FRAIS, tva_sur_marge)
    assert a > 0 and a % 100 == 0
    assert marge(a, D("20000"), FRAIS, tva_sur_marge) >= D("2000")  # arrondi vers le bas : jamais sous la marge
    assert marge(a + 100, D("20000"), FRAIS, tva_sur_marge) < D("2000") + 100


def test_tva_recuperable_exemple_chiffre():
    # revente 24 000 TTC = 20 000 HT ; 20 000 - 500 - 2 000 = 17 500 = A x 1,12 -> 15 625 -> 15 600
    assert enchere_max(D("24000"), D("2000"), FRAIS, tva_sur_marge=False) == D("15600")


def test_marge_impossible():
    assert enchere_max(D("1500"), D("2000"), FRAIS, True) == 0


def test_lot_depuis_formulaire():
    lot = Lot.depuis_dict({"id_marque": "55", "id_modele": "19217", "marque": "Peugeot", "modele": "3008",
                           "annee": "2021", "mois": "4", "km": "85 000", "carburant": "diesel", "boite": "automatique",
                           "tva": "recuperable", "marge_visee": "2500", "frais_pct": "14,4", "frais_fixes": "300"})
    assert lot.km == 85000 and lot.immat.year == 2021 and not lot.tva_sur_marge
    assert lot.frais.pourcentage == D("0.144") and lot.marge_visee == D("2500")
    with pytest.raises(ValueError):
        Lot.depuis_dict({"id_marque": 55, "id_modele": 19217, "km": 1000})
