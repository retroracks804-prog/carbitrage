"""Calage de la cote sur les ventes observées par le suivi (carbitrage.suivi).

Une annonce retirée en moins de VENTE_RAPIDE_JOURS jours est prise pour une
vente à son dernier prix. Pour chaque modèle ayant au moins VENTES_MIN ventes
rapides, la cote est multipliée par la médiane de (prix de vente / cote) : elle
passe ainsi des prix affichés aux prix auxquels les voitures partent vraiment.

Le dossier du suivi est donné par la variable d'environnement CARBITRAGE_SUIVI ;
sans elle, pas de calage.
"""

from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path
from statistics import median

from .cote import Cote
from .revente import _norme

VENTE_RAPIDE_JOURS = 30
VENTES_MIN = 10
BORNES = (0.85, 1.05)  # garde-fou : un calage hors de ces bornes cache plutôt un problème de données


@lru_cache(maxsize=1)
def ventes_rapides() -> dict[tuple[str, str], list[dict]]:
    dossier = os.environ.get("CARBITRAGE_SUIVI")
    chemin = Path(dossier, "retirees.json") if dossier else None
    if not chemin or not chemin.exists():
        return {}
    par_modele: dict[tuple[str, str], list[dict]] = {}
    for r in json.loads(chemin.read_text(encoding="utf-8")):
        if r.get("issue") == "retiree" and r.get("jours_en_ligne") is not None and r["jours_en_ligne"] <= VENTE_RAPIDE_JOURS:
            par_modele.setdefault((_norme(r["marque"]), _norme(r["modele"])), []).append(r)
    return par_modele


def facteur(cote: Cote, cle: tuple[str, str], ventes: list[dict] | None = None) -> tuple[float, int]:
    """(facteur à appliquer à la cote, nombre de ventes utilisées) ; (1, n) si trop peu de ventes."""
    from ..suivi.base import vers_annonce

    ventes = ventes_rapides().get(cle, []) if ventes is None else ventes
    if len(ventes) < VENTES_MIN:
        return 1.0, len(ventes)
    rapports = []
    for v in ventes:
        a = vers_annonce(v)
        rapports.append(float(a.prix) / float(cote.estimer(a, pro=a.vendeur_pro).prix_ttc))
    return min(max(median(rapports), BORNES[0]), BORNES[1]), len(ventes)
