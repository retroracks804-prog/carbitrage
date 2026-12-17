"""Prix de revente estimé en France, d'après les annonces françaises comparables."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from statistics import median

from .annonce import Annonce


@dataclass(frozen=True)
class Estimation:
    prix_ttc: Decimal
    nb_comparables: int
    bas: Decimal  # 1er quartile
    haut: Decimal  # 3e quartile


def _norme(texte: str) -> str:
    return " ".join(texte.lower().replace("-", " ").split())


ENERGIES = {
    "essence": ("essence", "benzin", "benzina", "gasolina", "petrol", "benzine"),
    "diesel": ("diesel", "gasoil", "gazole"),
    "hybride": ("hybrid", "hybride", "ibrida", "híbrido", "hibrido"),
    "electrique": ("elektr", "électr", "electr", "elettric", "eléctric"),
    "gpl": ("gpl", "lpg", "autogas"),
}


def energie_commune(texte: str | None) -> str | None:
    """Ramène l'énergie de chaque langue à un même mot (Benzin, benzina -> essence)."""
    if not texte:
        return None
    t = texte.lower()
    # hybride avant électrique et essence : « Hybrid (Elektro/Benzin) » est un hybride
    for commun in ("hybride", "electrique", "diesel", "gpl", "essence"):
        if any(mot in t for mot in ENERGIES[commun]):
            return commun
    return _norme(texte)


def comparable(a: Annonce, ref: Annonce, ecart_annees: int = 1, ecart_km: float = 0.25) -> bool:
    if _norme(a.marque) != _norme(ref.marque) or _norme(a.modele) != _norme(ref.modele):
        return False
    if abs(a.date_premiere_immat.year - ref.date_premiere_immat.year) > ecart_annees:
        return False
    if ref.energie and a.energie and energie_commune(ref.energie) != energie_commune(a.energie):
        return False
    marge_km = max(ref.kilometrage * ecart_km, 10_000)
    return abs(a.kilometrage - ref.kilometrage) <= marge_km


def _quartile(valeurs: list[Decimal], q: float) -> Decimal:
    v = sorted(valeurs)
    i = (len(v) - 1) * q
    bas, haut = int(i), min(int(i) + 1, len(v) - 1)
    return v[bas] + (v[haut] - v[bas]) * Decimal(str(i - bas))


def estimer_revente(ref: Annonce, annonces_fr: list[Annonce], minimum: int = 3) -> Estimation | None:
    """Médiane des prix TTC des annonces françaises comparables, ou None si trop peu."""
    prix = [a.prix for a in annonces_fr if a.pays == "FR" and a.devise == "EUR" and comparable(a, ref)]
    if len(prix) < minimum:
        return None
    return Estimation(
        prix_ttc=Decimal(median(prix)).quantize(Decimal("1")),
        nb_comparables=len(prix),
        bas=_quartile(prix, 0.25).quantize(Decimal("1")),
        haut=_quartile(prix, 0.75).quantize(Decimal("1")),
    )
