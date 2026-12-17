"""Le cœur du produit : des annonces européennes aux meilleures affaires classées par marge."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from ..marge import FicheMarge, Parametres, RegimeVendeur, TypeVendeur, Vehicule, calculer_marge
from .annonce import Annonce
from .revente import Estimation, estimer_revente

KW_PAR_CH = Decimal("0.73549875")


def puissance_fiscale(a: Annonce) -> int | None:
    """Approximation des CV fiscaux français à partir des kW et du CO2.

    Formule administrative : CV = CO2/45 + (kW/40)^1,6, arrondie. Pour un
    électrique, seule la part kW compte.
    """
    if a.puissance_kw is None:
        return None
    co2 = 0 if a.electrique else (a.co2_g_km or 0)
    return max(1, round(co2 / 45 + (a.puissance_kw / 40) ** 1.6))


@dataclass(frozen=True)
class Affaire:
    annonce: Annonce
    estimation: Estimation
    fiche: FicheMarge


@dataclass(frozen=True)
class Ecartee:
    annonce: Annonce
    raison: str


def vers_vehicule(a: Annonce, revente: Decimal, region: str | None = None) -> Vehicule:
    cv = puissance_fiscale(a)
    if cv is None:
        raise ValueError("puissance inconnue")
    regime = None
    if a.vendeur_pro and a.tva_deductible is not None:
        regime = RegimeVendeur.NORMAL if a.tva_deductible else RegimeVendeur.MARGE
    return Vehicule(
        prix_achat=a.prix,
        devise=a.devise,
        prix_affiche_ht=a.prix_affiche_ht,
        pays_origine=a.pays,
        type_vendeur=TypeVendeur.PRO if a.vendeur_pro else TypeVendeur.PARTICULIER,
        regime_vendeur=regime,
        date_premiere_immat=a.date_premiere_immat,
        kilometrage=a.kilometrage,
        puissance_fiscale=cv,
        co2_g_km=a.co2_g_km,
        electrique=a.electrique,
        region_immatriculation=region,
        prix_revente_ttc=revente,
    )


def classer(
    annonces: list[Annonce],
    annonces_fr: list[Annonce],
    p: Parametres,
    date_achat: date,
    region: str | None = None,
    taxes_refacturees: bool = False,
) -> tuple[list[Affaire], list[Ecartee]]:
    """Calcule la marge de chaque annonce et les trie de la plus forte à la plus faible."""
    affaires: list[Affaire] = []
    ecartees: list[Ecartee] = []
    for a in annonces:
        estimation = estimer_revente(a, annonces_fr)
        if estimation is None:
            ecartees.append(Ecartee(a, "pas assez d'annonces françaises comparables pour estimer la revente"))
            continue
        try:
            fiche = calculer_marge(vers_vehicule(a, estimation.prix_ttc, region), p, date_achat,
                                   taxes_refacturees=taxes_refacturees)
        except ValueError as erreur:
            ecartees.append(Ecartee(a, str(erreur)))
            continue
        affaires.append(Affaire(a, estimation, fiche))
    affaires.sort(key=lambda x: x.fiche.marge_nette_ht, reverse=True)
    return affaires, ecartees
