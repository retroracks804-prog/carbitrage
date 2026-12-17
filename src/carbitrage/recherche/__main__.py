"""Lance une recherche et écrit son résultat en JSON.

    python -m carbitrage.recherche --criteres '{"marque": "renault", "modele": "clio"}' --sortie r.json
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
        c = CriteresRecherche.depuis_dict(json.loads(args.criteres))
        resultat = lancer(c, charger_pour_date(DOSSIER_PARAMETRES, jour), jour, collecter)
    except (ValueError, json.JSONDecodeError) as erreur:
        resultat = {"erreur": str(erreur), "resultats": []}
    args.sortie.parent.mkdir(parents=True, exist_ok=True)
    args.sortie.write_text(json.dumps(resultat, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{len(resultat['resultats'])} annonces, {resultat.get('chiffrees', 0)} chiffrées -> {args.sortie}")


if __name__ == "__main__":
    main()
