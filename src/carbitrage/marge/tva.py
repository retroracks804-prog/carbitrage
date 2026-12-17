"""Détermination du régime de TVA d'un achat, règles validées par le fondateur."""

from __future__ import annotations

from datetime import date

from .modeles import RegimeTVA, RegimeVendeur, TypeVendeur, Vehicule
from .parametres import Parametres


def mois_ecoules(depuis: date, jusqua: date) -> int:
    """Nombre de mois complets entre deux dates."""
    mois = (jusqua.year - depuis.year) * 12 + (jusqua.month - depuis.month)
    if jusqua.day < depuis.day:
        mois -= 1
    return max(mois, 0)


def est_neuf_fiscal(v: Vehicule, p: Parametres, date_achat: date) -> bool:
    """Moins de 6 mois depuis la 1re mise en circulation, ou au plus 6 000 km."""
    return (
        mois_ecoules(v.date_premiere_immat, date_achat) < p.neuf_fiscal_mois
        or v.kilometrage <= p.neuf_fiscal_km
    )


def determiner_regime(v: Vehicule, p: Parametres, date_achat: date) -> RegimeTVA:
    if p.est_hors_ue(v.pays_origine):
        return RegimeTVA.IMPORT
    if est_neuf_fiscal(v, p, date_achat):
        return RegimeTVA.NEUF_FISCAL
    if v.type_vendeur is TypeVendeur.PARTICULIER:
        return RegimeTVA.MARGE
    if v.regime_vendeur is RegimeVendeur.MARGE:
        return RegimeTVA.MARGE
    if v.regime_vendeur is RegimeVendeur.NORMAL:
        return RegimeTVA.RECUPERABLE
    raise ValueError(
        "Vendeur professionnel sans régime de TVA connu : préciser 'normal' ou 'marge'."
    )
