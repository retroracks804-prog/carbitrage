import math
import random
from datetime import date
from decimal import Decimal as D

from carbitrage.collecte import Annonce
from carbitrage.collecte.cote import ajuster

JOUR = date(2026, 12, 19)


def annonce(i, annee, km, kw, version, pro=True, prix=None):
    return Annonce(source="autoscout24", id_source=str(i), url="https://exemple.test", pays="FR", marque="Peugeot",
                   modele="3008", prix=D(str(prix)), devise="EUR", kilometrage=km,
                   date_premiere_immat=date(annee, 6, 1), vendeur_pro=pro, version=version,
                   energie="Diesel", boite="Automatique", puissance_kw=kw)


def marche(n, graine=1):
    """Prix synthétiques : -12 %/an, -1,5 % par 10 000 km, +10 % en GT, bruit de ±5 %."""
    r = random.Random(graine)
    refs = []
    for i in range(n):
        annee, km, gt = r.randint(2018, 2024), r.randint(10, 150) * 1000, r.random() < 0.3
        prix = 38000 * 0.88 ** (2026 - annee) * (1 - 0.015 * km / 10000) * (1.10 if gt else 1) * math.exp(r.gauss(0, 0.05))
        refs.append(annonce(i, annee, km, 96, "3008 1.5 BlueHDi GT" if gt else "3008 1.5 BlueHDi Allure",
                            pro=r.random() < 0.7, prix=round(prix)))
    return refs


def test_cote_retrouve_le_prix_du_marche():
    cote = ajuster(marche(150), JOUR)
    cible = annonce("x", 2021, 60000, 96, "3008 1.5 BlueHDi GT", prix=1)
    attendu = 38000 * 0.88 ** 5 * (1 - 0.015 * 6) * 1.10
    e = cote.estimer(cible)
    assert abs(float(e.prix_ttc) / attendu - 1) < 0.06
    assert e.bas < e.prix_ttc < e.haut
    assert e.nb_comparables == 150


def test_fourchette_couvre_environ_8_prix_sur_10():
    cote = ajuster(marche(150, graine=1), JOUR)
    tests = marche(200, graine=2)
    dedans = sum(cote.estimer(a, pro=a.vendeur_pro).bas <= a.prix <= cote.estimer(a, pro=a.vendeur_pro).haut for a in tests)
    assert 0.7 <= dedans / len(tests) <= 0.97


def test_pas_de_cote_sans_assez_d_annonces():
    assert ajuster(marche(10), JOUR) is None
