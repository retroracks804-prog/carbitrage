"""Prix de revente estimé en France, d'après les annonces françaises comparables.

On cherche d'abord des comparables très proches (même puissance, même boîte,
même niveau de finition). S'il y en a trop peu, on élargit par paliers, et
l'estimation dit à quel palier elle a été faite.
"""

from __future__ import annotations

import re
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
    precision: str = "large"  # "fine", "moyenne" ou "large"
    ventes: int = 0  # ventes réelles observées ayant servi à caler la cote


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


BOITE_AUTO = re.compile(r"\b(auto\w*|dsg|s ?tronic|tiptronic|edc|eat\d?|cvt|dct|steptronic|pdk)\b", re.I)
BOITE_MANUELLE = re.compile(r"\b(manu\w*|schalt\w*|handgeschakeld)\b", re.I)


def boite_commune(a: Annonce) -> str | None:
    """« automatique » ou « manuelle », d'après la boîte annoncée puis la version."""
    for texte in (a.boite or "", a.version):
        if BOITE_AUTO.search(texte):
            return "automatique"
        if BOITE_MANUELLE.search(texte):
            return "manuelle"
    return None


# Finitions sportives ou haut de gamme, qui se revendent nettement plus cher.
FINITION_HAUTE = re.compile(
    r"\b(r[ -]?line|gti|gtd|gte|golf r|amg|m[ -]?sport|s[ -]?line|rs[ -]?\d|st[ -]?line|gt[ -]?line|cupra|"
    r"vrs|n[ -]?line|inscription|r[ -]?design|vignale|platinum|exclusive)\b",
    re.I,
)


def finition_haute(a: Annonce) -> bool:
    return bool(FINITION_HAUTE.search(a.version or ""))


@dataclass(frozen=True)
class Palier:
    nom: str
    ecart_puissance: float | None  # None : puissance non comparée
    meme_boite: bool
    meme_finition: bool


PALIERS = (
    Palier("fine", 0.10, True, True),
    Palier("moyenne", 0.20, True, False),
    Palier("large", None, False, False),
)


def comparable(a: Annonce, ref: Annonce, palier: Palier = PALIERS[-1],
               ecart_annees: int = 1, ecart_km: float = 0.25) -> bool:
    if _norme(a.marque) != _norme(ref.marque) or _norme(a.modele) != _norme(ref.modele):
        return False
    if abs(a.date_premiere_immat.year - ref.date_premiere_immat.year) > ecart_annees:
        return False
    if ref.energie and a.energie and energie_commune(ref.energie) != energie_commune(a.energie):
        return False
    if abs(a.kilometrage - ref.kilometrage) > max(ref.kilometrage * ecart_km, 10_000):
        return False
    if palier.ecart_puissance is not None:
        if not (a.puissance_kw and ref.puissance_kw):
            return False
        if abs(a.puissance_kw - ref.puissance_kw) > ref.puissance_kw * palier.ecart_puissance:
            return False
    if palier.meme_boite:
        ba, br = boite_commune(a), boite_commune(ref)
        if ba is None or br is None or ba != br:
            return False
    if palier.meme_finition and finition_haute(a) != finition_haute(ref):
        return False
    return True


def _quartile(valeurs: list[Decimal], q: float) -> Decimal:
    v = sorted(valeurs)
    i = (len(v) - 1) * q
    bas, haut = int(i), min(int(i) + 1, len(v) - 1)
    return v[bas] + (v[haut] - v[bas]) * Decimal(str(i - bas))


def estimer_revente(ref: Annonce, annonces_fr: list[Annonce], minimum: int = 3) -> Estimation | None:
    """Médiane des prix TTC des comparables français, au palier le plus fin qui en a assez."""
    francaises = [a for a in annonces_fr if a.pays == "FR" and a.devise == "EUR"]
    for palier in PALIERS:
        prix = [a.prix for a in francaises if comparable(a, ref, palier)]
        if len(prix) >= minimum:
            return Estimation(
                prix_ttc=Decimal(median(prix)).quantize(Decimal("1")),
                nb_comparables=len(prix),
                bas=_quartile(prix, 0.25).quantize(Decimal("1")),
                haut=_quartile(prix, 0.75).quantize(Decimal("1")),
                precision=palier.nom,
            )
    return None
