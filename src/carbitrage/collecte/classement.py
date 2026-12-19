"""Le cœur du produit : des annonces européennes aux meilleures affaires classées par marge."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from ..marge import FicheMarge, Parametres, RegimeVendeur, TypeVendeur, Vehicule, calculer_marge
from .annonce import Annonce
from dataclasses import replace

from . import calage
from .cote import Cote, ajuster
from .revente import Estimation, _norme, estimer_revente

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
    marge_min: Decimal | None = None  # revente au bas de la fourchette
    marge_max: Decimal | None = None  # revente au haut de la fourchette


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
    # Une cote par modèle, apprise sur ses annonces françaises ; à défaut (moins de
    # 20 annonces), médiane des annonces les plus proches.
    par_modele: dict[tuple[str, str], list[Annonce]] = {}
    for r in annonces_fr:
        par_modele.setdefault((_norme(r.marque), _norme(r.modele)), []).append(r)
    cotes: dict[tuple[str, str], Cote | None] = {}
    facteurs: dict[tuple[str, str], tuple[float, int]] = {}

    def marge(a: Annonce, revente: Decimal) -> FicheMarge:
        return calculer_marge(vers_vehicule(a, revente, region), p, date_achat, taxes_refacturees=taxes_refacturees)

    for a in annonces:
        cle = (_norme(a.marque), _norme(a.modele))
        if cle not in cotes:
            cotes[cle] = ajuster(par_modele.get(cle, []), date_achat)
            facteurs[cle] = calage.facteur(cotes[cle], cle) if cotes[cle] else (1.0, 0)
        cote = cotes[cle]
        estimation = cote.estimer(a) if cote else estimer_revente(a, annonces_fr)
        f, n = facteurs[cle]
        if estimation is not None and n >= calage.VENTES_MIN:
            x = lambda v: Decimal(str(round(float(v) * f / 10) * 10))
            estimation = replace(estimation, prix_ttc=x(estimation.prix_ttc), bas=x(estimation.bas),
                                 haut=x(estimation.haut), ventes=n)
        if estimation is None:
            ecartees.append(Ecartee(a, "pas assez d'annonces françaises comparables pour estimer la revente"))
            continue
        try:
            fiche = marge(a, estimation.prix_ttc)
            mini, maxi = (marge(a, estimation.bas).marge_nette_ht, marge(a, estimation.haut).marge_nette_ht)
        except ValueError as erreur:
            ecartees.append(Ecartee(a, str(erreur)))
            continue
        affaires.append(Affaire(a, estimation, fiche, mini, maxi))
    affaires.sort(key=lambda x: x.fiche.marge_nette_ht, reverse=True)
    return affaires, ecartees
