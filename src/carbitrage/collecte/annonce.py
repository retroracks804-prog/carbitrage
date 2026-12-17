"""Une annonce collectée, sous une forme commune à tous les sites sources.

Aucune donnée personnelle du vendeur n'est gardée (nom, téléphone, e-mail,
adresse exacte) : seulement son type et son pays.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal


@dataclass(frozen=True)
class Annonce:
    source: str  # ex. "autoscout24"
    id_source: str
    url: str
    pays: str  # code ISO à 2 lettres du lieu de vente
    marque: str
    modele: str
    prix: Decimal
    devise: str
    kilometrage: int
    date_premiere_immat: date
    vendeur_pro: bool
    version: str = ""
    energie: str | None = None
    boite: str | None = None
    puissance_kw: int | None = None
    co2_g_km: int | None = None
    tva_deductible: bool | None = None  # le vendeur pro facture la TVA : None si inconnu
    prix_affiche_ht: bool = False
    electrique: bool = False
    categorie: str = "voiture"  # "voiture", "utilitaire" ou "moto"
    id_marque: int | None = None  # identifiants du site source, pour retrouver le même modèle ailleurs
    id_modele: int | None = None
    photo: str | None = None  # adresse de la photo principale sur le site source (non copiée)
