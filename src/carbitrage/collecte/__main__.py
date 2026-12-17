"""Cherche les meilleures affaires sur AutoScout24 et les classe par marge nette.

    python -m carbitrage.collecte --pays DE BE --marque volkswagen --modele golf --prix-max 30000

Les annonces françaises du même modèle servent à estimer le prix de revente.
"""

from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path

from ..marge.__main__ import euros
from ..marge.parametres import charger_pour_date
from . import autoscout24
from .classement import Ecartee, classer

DOSSIER_PARAMETRES = Path(__file__).resolve().parents[3] / "parametres"


def collecter(pays: str, c: autoscout24.Criteres, pages: int) -> list:
    """Collecte un pays ; une erreur sur ce pays est signalée sans arrêter les autres."""
    trouvees = []
    try:
        for a in autoscout24.rechercher(pays, c, pages):
            trouvees.append(a)
    except Exception as erreur:
        print(f"[{pays}] collecte interrompue : {erreur}")
    return trouvees


def main() -> None:
    parser = argparse.ArgumentParser(description="Meilleures affaires Carbitrage")
    parser.add_argument("--pays", nargs="+", default=["DE"], choices=sorted(autoscout24.DOMAINES))
    parser.add_argument("--marque", required=True)
    parser.add_argument("--modele", default="")
    parser.add_argument("--prix-min", type=int, default=1000)
    parser.add_argument("--prix-max", type=int)
    parser.add_argument("--km-max", type=int)
    parser.add_argument("--annee-min", type=int)
    parser.add_argument("--pages", type=int, default=2)
    parser.add_argument("--pages-fr", type=int, default=10, help="pages d'annonces françaises pour estimer la revente")
    parser.add_argument("--top", type=int, default=10)
    parser.add_argument("--taxes-garage", action="store_true",
                        help="carte grise et malus payés par le garage (par défaut : refacturés au client)")
    parser.add_argument("--precision-min", choices=("fine", "moyenne", "large"), default="moyenne",
                        help="précision minimale de la revente estimée pour classer une annonce")
    args = parser.parse_args()

    c = autoscout24.Criteres(args.marque, args.modele, args.prix_max, args.prix_min, args.km_max, args.annee_min)
    jour = date.today()
    annonces = [a for pays in args.pays for a in collecter(pays, c, args.pages)]
    references_fr = collecter(
        "FR", autoscout24.Criteres(args.marque, args.modele, prix_min=args.prix_min, km_max=args.km_max, annee_min=args.annee_min), args.pages_fr
    )
    affaires, ecartees = classer(annonces, references_fr, charger_pour_date(DOSSIER_PARAMETRES, jour), jour,
                                 taxes_refacturees=not args.taxes_garage)
    ordre = ("fine", "moyenne", "large")
    imprecises = [af for af in affaires if ordre.index(af.estimation.precision) > ordre.index(args.precision_min)]
    affaires = [af for af in affaires if af not in imprecises]
    ecartees += [Ecartee(af.annonce, f"revente estimée trop imprécise (comparables {af.estimation.precision}s)")
                 for af in imprecises]

    print(f"{len(annonces)} annonces collectées, {len(affaires)} chiffrées, {len(ecartees)} écartées.\n")
    for i, af in enumerate(affaires[: args.top], 1):
        a, f = af.annonce, af.fiche
        version = a.version[len(a.modele):].strip() if a.version.lower().startswith(a.modele.lower()) else a.version
        print(f"{i:>2}. {euros(f.marge_nette_ht)} HT de marge  |  {a.marque} {a.modele} {version}".rstrip())
        print(f"    {a.pays}, {a.date_premiere_immat:%m/%Y}, {a.kilometrage:,} km".replace(",", " ")
              + f"  |  achat {euros(f.achat_ht)} HT  |  revente {euros(af.estimation.prix_ttc)} TTC"
              + f" ({af.estimation.nb_comparables} comparables, précision {af.estimation.precision})")
        if f.prix_client_ttc is not None and f.malus + f.carte_grise > 0:
            print(f"    prix client {euros(f.prix_client_ttc)} TTC, dont carte grise et malus refacturés"
                  f" {euros(f.malus + f.carte_grise)} (malus {euros(f.malus)})")
        print(f"    {a.url}")
    if ecartees:
        raisons: dict[str, int] = {}
        for e in ecartees:
            raisons[e.raison] = raisons.get(e.raison, 0) + 1
        print("\nÉcartées :")
        for raison, n in sorted(raisons.items(), key=lambda x: -x[1]):
            print(f"  {n:>3} : {raison}")


if __name__ == "__main__":
    main()
