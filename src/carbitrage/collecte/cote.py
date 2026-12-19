"""Cote de revente d'un modèle, apprise sur les annonces françaises du même modèle.

Pour chaque modèle, on mesure comment le prix varie avec l'âge, le kilométrage,
la puissance, l'énergie, la boîte, le type de vendeur et les mots de la version
(« GT Line », « 1.5 dCi », « M Sport »...). C'est une régression sur le
logarithme du prix, avec un amortissement (ridge) pour ne pas sur-réagir aux
mots rares, et sans les annonces aberrantes (prix d'appel, épaves).

Le prix est estimé comme pour une vente par un professionnel (le marchand
revend). La fourchette vient de l'écart entre la cote et les prix réellement
affichés : 8 annonces sur 10 tombent dedans (validation croisée sur 2 036
annonces françaises de 17 modèles, le 2026-12-19 : écart médian 6,8 %,
contre 8,4 % pour la médiane des annonces proches).

Calcul en Python pur, sans bibliothèque externe.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from .annonce import Annonce
from .revente import Estimation, boite_commune, energie_commune

MINIMUM_REFERENCES = 20
AMORTI_BASE = 0.3
AMORTI_MOTS = 3.0
MOTS_MIN = 4  # un mot de version doit apparaître dans au moins 4 annonces
QUANTILE_BAS, QUANTILE_HAUT = 0.10, 0.90
ELARGISSEMENT = 1.6  # réglé pour que 8 prix réels sur 10 tombent dans la fourchette (validation croisée)
MOT = re.compile(r"[a-z0-9]+(?:[.,][0-9])?")


def _mots(a: Annonce) -> set[str]:
    return set(MOT.findall((a.version or "").lower().replace("-", " ")))


def _resoudre(m: list[list[float]], b: list[float]) -> list[float]:
    """Système linéaire par élimination de Gauss avec pivot partiel."""
    n = len(b)
    a = [ligne[:] + [b[i]] for i, ligne in enumerate(m)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(a[r][c]))
        a[c], a[p] = a[p], a[c]
        piv = a[c][c] or 1e-12
        for r in range(c + 1, n):
            f = a[r][c] / piv
            if f:
                ligne_r, ligne_c = a[r], a[c]
                for k in range(c, n + 1):
                    ligne_r[k] -= f * ligne_c[k]
    x = [0.0] * n
    for c in range(n - 1, -1, -1):
        x[c] = (a[c][n] - sum(a[c][k] * x[k] for k in range(c + 1, n))) / (a[c][c] or 1e-12)
    return x


def _ridge(lignes: list[list[float]], y: list[float], amorti: list[float]) -> list[float]:
    n = len(amorti)
    xtx = [[0.0] * n for _ in range(n)]
    xty = [0.0] * n
    for x, v in zip(lignes, y):
        for i in range(n):
            xi = x[i]
            if xi:
                xty[i] += xi * v
                ligne = xtx[i]
                for j in range(n):
                    if x[j]:
                        ligne[j] += xi * x[j]
    for i in range(n):
        xtx[i][i] += amorti[i]
    return _resoudre(xtx, xty)


def _quantile(v: list[float], q: float) -> float:
    v = sorted(v)
    i = (len(v) - 1) * q
    b, h = int(i), min(int(i) + 1, len(v) - 1)
    return v[b] + (v[h] - v[b]) * (i - b)


@dataclass
class Cote:
    jour: date
    energies: list[str]
    vocabulaire: list[str]
    poids: list[float]
    ecart_bas: float  # écart (en log) sous la cote pour le bas de la fourchette
    ecart_haut: float
    nb_references: int

    def _variables(self, a: Annonce, pro: bool) -> list[float]:
        age = max(0.0, (self.jour - a.date_premiere_immat).days / 365.25)
        kw = a.puissance_kw or 0
        e = energie_commune(a.energie)
        mots = _mots(a)
        return ([1.0, age, age * age, math.log((a.kilometrage or 0) + 5000),
                 math.log(kw) if kw else 0.0, 0.0 if kw else 1.0,
                 1.0 if boite_commune(a) == "automatique" else 0.0, 1.0 if pro else 0.0]
                + [1.0 if e == x else 0.0 for x in self.energies]
                + [1.0 if m in mots else 0.0 for m in self.vocabulaire])

    def estimer(self, a: Annonce, pro: bool = True) -> Estimation:
        """Prix de revente TTC en France, par défaut pour une vente par un professionnel."""
        log_prix = sum(w * x for w, x in zip(self.poids, self._variables(a, pro=pro)))
        prix = math.exp(log_prix)
        bas, haut = math.exp(log_prix + self.ecart_bas), math.exp(log_prix + self.ecart_haut)
        demi = (haut - bas) / 2 / prix
        precision = "fine" if demi <= 0.13 else "moyenne" if demi <= 0.17 else "large"
        arrondi = lambda x: Decimal(str(round(x / 10) * 10))
        return Estimation(prix_ttc=arrondi(prix), nb_comparables=self.nb_references,
                          bas=arrondi(bas), haut=arrondi(haut), precision=precision)


def ajuster(annonces_fr: list[Annonce], jour: date) -> Cote | None:
    """Apprend la cote d'un modèle sur ses annonces françaises ; None s'il y en a trop peu."""
    refs = [a for a in annonces_fr if a.pays == "FR" and a.devise == "EUR" and a.prix > 0]
    if len(refs) < MINIMUM_REFERENCES:
        return None
    energies = sorted({energie_commune(a.energie) for a in refs} - {None})
    compte = Counter(m for a in refs for m in _mots(a))
    vocabulaire = sorted(m for m, n in compte.items() if MOTS_MIN <= n < len(refs) * 0.9)
    cote = Cote(jour, energies, vocabulaire, [], 0.0, 0.0, len(refs))
    nb_base = 8 + len(energies)
    amorti = [0.0] + [AMORTI_BASE] * (nb_base - 1) + [AMORTI_MOTS] * len(vocabulaire)
    lignes = [cote._variables(a, pro=a.vendeur_pro) for a in refs]
    y = [math.log(float(a.prix)) for a in refs]

    poids = _ridge(lignes, y, amorti)
    residus = [v - sum(w * x for w, x in zip(poids, l)) for l, v in zip(lignes, y)]
    dispersion = _quantile([abs(r) for r in residus], 0.5) * 1.4826 or 1e-6
    gardees = [i for i, r in enumerate(residus) if abs(r) < 3 * dispersion]  # sans les annonces aberrantes
    poids = _ridge([lignes[i] for i in gardees], [y[i] for i in gardees], amorti)
    residus = [y[i] - sum(w * x for w, x in zip(poids, lignes[i])) for i in gardees]

    cote.poids = poids
    cote.ecart_bas = _quantile(residus, QUANTILE_BAS) * ELARGISSEMENT
    cote.ecart_haut = _quantile(residus, QUANTILE_HAUT) * ELARGISSEMENT
    return cote
