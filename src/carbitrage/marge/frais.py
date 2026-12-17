"""Frais annexes : transport, douane, documents, carte grise, malus."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from .modeles import Vehicule
from .parametres import Parametres
from .tva import mois_ecoules

ZERO = Decimal("0")


def transport_ht(v: Vehicule, p: Parametres, forfait_marchand: Decimal | None) -> Decimal | None:
    """Forfait du marchand s'il en a saisi un, sinon forfait par défaut du pays."""
    if forfait_marchand is not None:
        return forfait_marchand
    return p.transport_par_pays.get(v.pays_origine.upper())


def douane(valeur_ht: Decimal, v: Vehicule, p: Parametres) -> Decimal:
    """Droits de douane sur la valeur du véhicule rendu (achat + transport).

    La TVA à l'import n'apparaît pas : elle est déductible pour le marchand.
    """
    taux = p.taux_douane_par_pays.get(v.pays_origine.upper(), p.taux_douane_defaut)
    return valeur_ht * taux


def immatricule_en_france(v: Vehicule) -> bool:
    return v.pays_origine.upper() == "FR"


def documents_ht(v: Vehicule, p: Parametres) -> Decimal:
    return ZERO if immatricule_en_france(v) else p.documents_import_ht


def carte_grise(v: Vehicule, p: Parametres) -> Decimal:
    """Carte grise française, due seulement pour un véhicule importé."""
    if immatricule_en_france(v):
        return ZERO
    region = v.region_immatriculation
    tarif = p.carte_grise_tarif_cv.get(region, p.carte_grise_tarif_cv_defaut) if region else p.carte_grise_tarif_cv_defaut
    if v.electrique and region in p.regions_exonerant_electrique:
        tarif = ZERO
    return tarif * v.puissance_fiscale + p.carte_grise_frais_fixes


def malus_brut(co2: int, p: Parametres) -> Decimal:
    seuils = sorted(p.malus_bareme)
    if not seuils or co2 < seuils[0]:
        return ZERO
    applicable = max(s for s in seuils if s <= co2)
    return p.malus_bareme[applicable]


def malus(v: Vehicule, p: Parametres, date_achat: date) -> Decimal | None:
    """Malus CO2 à la 1re immatriculation en France d'un véhicule importé.

    Réduit d'un pourcentage fixe par période de 12 mois entamée depuis la
    1re immatriculation. Retourne None si le CO2 est inconnu.
    """
    if immatricule_en_france(v) or v.electrique:
        return ZERO
    if v.co2_g_km is None:
        return None
    periodes = mois_ecoules(v.date_premiere_immat, date_achat) // 12 + 1
    coef = max(ZERO, Decimal(1) - p.malus_decote_par_an * periodes)
    return malus_brut(v.co2_g_km, p) * coef
