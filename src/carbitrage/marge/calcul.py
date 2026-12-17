"""Calcul de la marge nette d'un véhicule acheté en Europe et revendu en France."""

from __future__ import annotations

from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from . import frais
from .modeles import FicheMarge, RegimeTVA, TypeVendeur, Vehicule
from .parametres import Parametres
from .tva import determiner_regime

ZERO = Decimal("0")
CENTIME = Decimal("0.01")


def _arrondi(x: Decimal) -> Decimal:
    return x.quantize(CENTIME, rounding=ROUND_HALF_UP)


def en_euros(montant: Decimal, devise: str, p: Parametres) -> Decimal:
    devise = devise.upper()
    if devise == "EUR":
        return montant
    if devise not in p.taux_change:
        raise ValueError(f"Taux de change manquant pour la devise {devise}.")
    return montant * p.taux_change[devise]


def _achat(v: Vehicule, regime: RegimeTVA, p: Parametres) -> tuple[Decimal, Decimal]:
    """Retourne (base de coût HT, montant réellement payé au vendeur)."""
    prix = en_euros(v.prix_achat, v.devise, p)
    pays = v.pays_origine.upper()

    if regime is RegimeTVA.MARGE or v.type_vendeur is TypeVendeur.PARTICULIER:
        # Aucune TVA récupérable : le prix payé est le coût.
        return prix, prix

    # Vendeur pro facturant normalement : on retrouve le HT si l'annonce est TTC.
    if v.prix_affiche_ht:
        ht = prix
    else:
        taux_pays = p.taux_tva_pays.get(pays)
        if taux_pays is None:
            raise ValueError(f"Taux de TVA manquant pour le pays {pays}.")
        ht = prix / (1 + taux_pays)

    # Achat en France : le vendeur facture la TVA française (déductible).
    # Achat UE entre pros ou hors UE à l'export : payé HT.
    paye = ht * (1 + p.taux_tva_france) if pays == "FR" else ht
    return ht, paye


def calculer_marge(
    v: Vehicule,
    p: Parametres,
    date_achat: date,
    transport_marchand: Decimal | None = None,
    taxes_refacturees: bool = False,
) -> FicheMarge:
    """Marge nette HT. Avec taxes_refacturees, carte grise et malus sont refacturés
    au client : ils sortent du coût de revient et s'ajoutent à son prix total."""
    alertes: list[str] = []
    if p.provisoire:
        alertes.append("Barèmes provisoires : résultat indicatif, à ne pas utiliser pour acheter.")

    regime = determiner_regime(v, p, date_achat)
    achat_ht, achat_paye = _achat(v, regime, p)

    transport = frais.transport_ht(v, p, transport_marchand)
    if transport is None:
        alertes.append(f"Pas de forfait transport pour {v.pays_origine} : transport compté à 0.")
        transport = ZERO

    droits = frais.douane(achat_ht + transport, v, p) if regime is RegimeTVA.IMPORT else ZERO
    documents = frais.documents_ht(v, p)
    carte_grise = frais.carte_grise(v, p)

    malus = frais.malus(v, p, date_achat)
    if malus is None:
        alertes.append(
            "CO2 inconnu : malus non calculé, prix total client sous-estimé possible."
            if taxes_refacturees else "CO2 inconnu : malus non calculé, marge surestimée possible."
        )
        malus = ZERO

    taxes = carte_grise + malus
    cout = achat_ht + transport + droits + documents + (ZERO if taxes_refacturees else taxes)

    revente_ttc = v.prix_revente_ttc
    if regime is RegimeTVA.MARGE:
        # TVA sur la seule marge : (revente TTC - prix d'achat) x taux / (1 + taux).
        base = max(ZERO, revente_ttc - achat_ht)
        tva_due = base * p.taux_tva_france / (1 + p.taux_tva_france)
    else:
        tva_due = revente_ttc - revente_ttc / (1 + p.taux_tva_france)
    revente_ht = revente_ttc - tva_due

    marge = revente_ht - cout
    prix_client = None
    if taxes_refacturees:
        prix_client = v.prix_revente_ttc + taxes
        if malus > 0:
            alertes.append(
                f"Malus refacturé : le client paiera {f"{_arrondi(malus):,.2f}".replace(",", " ").replace(".", ",")} € de plus que pour un véhicule "
                "équivalent déjà immatriculé en France, au prix estimé."
            )
    if marge < 0:
        alertes.append("Marge négative : affaire non rentable.")

    return FicheMarge(
        regime=regime,
        achat_ht=_arrondi(achat_ht),
        achat_ttc=_arrondi(achat_paye),
        transport_ht=_arrondi(transport),
        douane=_arrondi(droits),
        documents_ht=_arrondi(documents),
        carte_grise=_arrondi(carte_grise),
        malus=_arrondi(malus),
        cout_revient_ht=_arrondi(cout),
        revente_ttc=_arrondi(revente_ttc),
        revente_ht=_arrondi(revente_ht),
        tva_due_revente=_arrondi(tva_due),
        marge_nette_ht=_arrondi(marge),
        alertes=tuple(alertes),
        taxes_refacturees=taxes_refacturees,
        prix_client_ttc=None if prix_client is None else _arrondi(prix_client),
    )
