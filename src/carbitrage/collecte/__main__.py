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
from .classement import classer

DOSSIER_PARAMETRES = Path(__file__).resolve().parents[3] / "parametres"


def main() -> None:
    parser = argparse.ArgumentParser(description="Meilleures affaires Carbitrage")
    parser.add_argument("--pays", nargs="+", default=["DE"], choices=sorted(autoscout24.DOMAINES))
    parser.add_argument("--marque", required=True)
    parser.add_argument("--modele", default="")
    parser.add_argument("--prix-max", type=int)
    parser.add_argument("--km-max", type=int)
    parser.add_argument("--annee-min", type=int)
    parser.add_argument("--pages", type=int, default=2)
    parser.add_argument("--top", type=int, default=10)
    args = parser.parse_args()

    c = autoscout24.Criteres(args.marque, args.modele, args.prix_max, args.km_max, args.annee_min)
    jour = date.today()
    annonces = [a for pays in args.pays for a in autoscout24.rechercher(pays, c, args.pages)]
    references_fr = list(autoscout24.rechercher(
        "FR", autoscout24.Criteres(args.marque, args.modele, km_max=args.km_max, annee_min=args.annee_min), args.pages + 2
    ))
    affaires, ecartees = classer(annonces, references_fr, charger_pour_date(DOSSIER_PARAMETRES, jour), jour)

    print(f"{len(annonces)} annonces collectées, {len(affaires)} chiffrées, {len(ecartees)} écartées.\n")
    for i, af in enumerate(affaires[: args.top], 1):
        a, f = af.annonce, af.fiche
        print(f"{i:>2}. {euros(f.marge_nette_ht)} HT de marge  |  {a.marque} {a.modele} {a.version}".rstrip())
        print(f"    {a.pays}, {a.date_premiere_immat:%m/%Y}, {a.kilometrage:,} km".replace(",", " ")
              + f"  |  achat {euros(f.achat_ht)} HT  |  revente {euros(af.estimation.prix_ttc)} TTC"
              + f" ({af.estimation.nb_comparables} comparables)")
        print(f"    {a.url}")


if __name__ == "__main__":
    main()
