"""Forfaits transport recalculés à partir des prix réels saisis par les marchands.

Quand un marchand saisit son propre coût de transport, il devient une
observation. Dès qu'un pays a assez d'observations récentes, le forfait par
défaut de ce pays devient leur médiane : il suit ainsi les prix du marché.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from statistics import median

from .commun import ecrire_auto


@dataclass(frozen=True)
class Observation:
    pays: str
    montant_ht: Decimal
    jour: date


def forfaits(
    observations: list[Observation],
    aujourd_hui: date,
    minimum: int = 5,
    fenetre_jours: int = 90,
) -> dict[str, Decimal]:
    """Médiane par pays des observations des `fenetre_jours` derniers jours."""
    depuis = aujourd_hui - timedelta(days=fenetre_jours)
    par_pays: dict[str, list[Decimal]] = {}
    for o in observations:
        if o.jour >= depuis:
            par_pays.setdefault(o.pays.upper(), []).append(o.montant_ht)
    return {
        pays: Decimal(median(montants)).quantize(Decimal("1"))
        for pays, montants in par_pays.items()
        if len(montants) >= minimum
    }


def mettre_a_jour(dossier: str | Path, observations: list[Observation], aujourd_hui: date) -> dict[str, Decimal]:
    resultat = forfaits(observations, aujourd_hui)
    if resultat:
        ecrire_auto(dossier, "transport_par_pays", resultat, source="saisies des marchands", jour=aujourd_hui)
    return resultat
