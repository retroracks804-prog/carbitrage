"""Lance une recherche et écrit son résultat en JSON.

    python -m carbitrage.recherche --criteres '{"marques": [60], "modele": 1961}' --sortie r.json
"""

from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path

from ..collecte.__main__ import DOSSIER_PARAMETRES, collecter
from ..marge.parametres import charger_pour_date
from .moteur import CriteresRecherche, lancer


def main() -> None:
    parser = argparse.ArgumentParser(description="Recherche Carbitrage à la demande")
    parser.add_argument("--criteres", required=True, help="critères en JSON")
    parser.add_argument("--sortie", type=Path, required=True)
    args = parser.parse_args()

    jour = date.today()
    try:
        d = json.loads(args.criteres)
        if d.get("mode") == "enchere":  # conseil d'enchère sur un lot décrit par le marchand
            from ..enchere import Lot, conseiller
            resultat = {**conseiller(Lot.depuis_dict(d), jour, collecter), "resultats": []}
        else:
            c = CriteresRecherche.depuis_dict(d)
            resultat = lancer(c, charger_pour_date(DOSSIER_PARAMETRES, jour), jour, collecter)
    except (ValueError, json.JSONDecodeError) as erreur:
        resultat = {"erreur": str(erreur), "resultats": []}
    args.sortie.parent.mkdir(parents=True, exist_ok=True)
    args.sortie.write_text(json.dumps(resultat, ensure_ascii=False) + "\n", encoding="utf-8")
    if resultat.get("mode") == "enchere":
        print(f"enchère max prudente {resultat['enchere_max_prudente']} €, probable {resultat['enchere_max_probable']} €")
    print(f"{len(resultat['resultats'])} annonces, {resultat.get('chiffrees', 0)} chiffrées -> {args.sortie}")


if __name__ == "__main__":
    main()
