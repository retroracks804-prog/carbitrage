"""Prix d'adjudication maximum, en HT, pour un acheteur professionnel.

Coût du lot = adjudication × (1 + frais acheteur %) + frais fixes + transport
+ préparation, tout en HT (la TVA sur les frais de la salle est récupérable).

- Lot à TVA récupérable (vendu par une société, ex. retour de location) : à la
  revente, TVA sur le prix total.
      marge = revente TTC / 1,2 − coût
- Lot à TVA sur marge (vendu par un particulier ou sous le régime de la marge) :
  TVA due sur (revente TTC − adjudication). Hypothèse prudente : les frais
  acheteur ne sont pas ajoutés au prix d'achat pour le calcul de cette marge
  fiscale (plus de TVA, donc marge plus basse). À valider par le comptable.
      marge = revente − (revente − adjudication) × t / (1 + t) − coût

Carte grise refacturée au client ; pas de malus (véhicule déjà immatriculé en
France).
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, ROUND_DOWN

TAUX_TVA = Decimal("0.20")


@dataclass(frozen=True)
class FraisSalle:
    pourcentage: Decimal = Decimal("0.12")  # frais acheteur en % de l'adjudication, HT
    fixes: Decimal = Decimal("250")  # frais fixes par lot, HT
    transport: Decimal = Decimal("250")  # de la salle au garage, HT
    preparation: Decimal = Decimal("0")  # remise en état prévue, HT


def cout_lot(adjudication: Decimal, frais: FraisSalle) -> Decimal:
    return adjudication * (1 + frais.pourcentage) + frais.fixes + frais.transport + frais.preparation


def marge(adjudication: Decimal, revente_ttc: Decimal, frais: FraisSalle, tva_sur_marge: bool) -> Decimal:
    if tva_sur_marge:
        tva = max(Decimal(0), revente_ttc - adjudication) * TAUX_TVA / (1 + TAUX_TVA)
    else:
        tva = revente_ttc - revente_ttc / (1 + TAUX_TVA)
    return revente_ttc - tva - cout_lot(adjudication, frais)


def enchere_max(revente_ttc: Decimal, marge_visee: Decimal, frais: FraisSalle, tva_sur_marge: bool) -> Decimal:
    """Adjudication maximale (arrondie à la centaine inférieure) pour garder marge_visee HT ; 0 si impossible."""
    autres = frais.fixes + frais.transport + frais.preparation
    k = TAUX_TVA / (1 + TAUX_TVA)
    if tva_sur_marge:
        a = (revente_ttc * (1 - k) - autres - marge_visee) / (1 + frais.pourcentage - k)
        a = min(a, revente_ttc)  # au-delà, plus de TVA sur marge : formule de la TVA récupérable sans TVA
    else:
        a = (revente_ttc / (1 + TAUX_TVA) - autres - marge_visee) / (1 + frais.pourcentage)
    if a <= 0:
        return Decimal(0)
    return (a / 100).to_integral_value(rounding=ROUND_DOWN) * 100
