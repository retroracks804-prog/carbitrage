"""Données d'entrée et de sortie du moteur de calcul de marge."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import Enum


class TypeVendeur(str, Enum):
    PARTICULIER = "particulier"
    PRO = "pro"


class RegimeVendeur(str, Enum):
    """Régime de TVA appliqué par un vendeur professionnel."""

    NORMAL = "normal"  # facture avec TVA sur le prix total
    MARGE = "marge"  # vend lui-même sous le régime de la TVA sur marge


class RegimeTVA(str, Enum):
    """Régime de TVA retenu pour le marchand qui achète puis revend en France."""

    RECUPERABLE = "recuperable"  # achat HT à un pro assujetti, TVA à 20 % sur la revente totale
    MARGE = "marge"  # aucune TVA récupérable, TVA à 20 % sur la seule marge
    NEUF_FISCAL = "neuf_fiscal"  # moins de 6 mois ou au plus 6 000 km : TVA due en France
    IMPORT = "import"  # achat hors UE : douane + TVA import déductible


@dataclass(frozen=True)
class Vehicule:
    """Ce que l'analyse d'une annonce fournit au calcul."""

    prix_achat: Decimal  # prix affiché dans l'annonce, dans sa devise
    pays_origine: str  # code ISO à 2 lettres (DE, BE, CH...)
    type_vendeur: TypeVendeur
    date_premiere_immat: date
    kilometrage: int
    puissance_fiscale: int  # chevaux fiscaux français
    prix_revente_ttc: Decimal  # revente estimée en France, TTC
    devise: str = "EUR"
    prix_affiche_ht: bool = False  # True si le prix de l'annonce est déjà HT
    regime_vendeur: RegimeVendeur | None = None  # obligatoire pour un vendeur pro
    co2_g_km: int | None = None
    electrique: bool = False
    region_immatriculation: str | None = None  # région française du marchand


@dataclass(frozen=True)
class FicheMarge:
    """Résultat détaillé, montants en euros arrondis au centime."""

    regime: RegimeTVA
    achat_ht: Decimal
    achat_ttc: Decimal  # ce que le marchand débourse réellement à l'achat
    transport_ht: Decimal
    douane: Decimal
    documents_ht: Decimal
    carte_grise: Decimal  # taxes, hors champ de la TVA
    malus: Decimal  # taxe, hors champ de la TVA
    cout_revient_ht: Decimal
    revente_ttc: Decimal
    revente_ht: Decimal  # revente diminuée de la TVA due
    tva_due_revente: Decimal
    marge_nette_ht: Decimal
    alertes: tuple[str, ...] = ()
    # Carte grise et malus refacturés au client final : hors du coût de revient,
    # ajoutés au prix qu'il paie au total.
    taxes_refacturees: bool = False
    prix_client_ttc: Decimal | None = None
