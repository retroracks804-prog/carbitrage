"""Lance les mises à jour. À planifier (cron ou file de tâches) :

    python -m carbitrage.mise_a_jour taux        # chaque jour ouvré
    python -m carbitrage.mise_a_jour veille      # chaque jour
    python -m carbitrage.mise_a_jour transport observations.json   # chaque semaine
"""

from __future__ import annotations

import argparse
import json
from datetime import date
from decimal import Decimal
from pathlib import Path

from . import taux_change, transport, veille

DOSSIER_DEFAUT = Path(__file__).resolve().parents[3] / "parametres"


def main() -> None:
    parser = argparse.ArgumentParser(description="Mise à jour des barèmes Carbitrage")
    parser.add_argument("action", choices=["taux", "veille", "transport"])
    parser.add_argument("observations", nargs="?", type=Path, help="JSON des saisies transport")
    parser.add_argument("--parametres", type=Path, default=DOSSIER_DEFAUT)
    args = parser.parse_args()
    aujourd_hui = date.today()

    if args.action == "taux":
        jour = taux_change.mettre_a_jour(args.parametres)
        print(f"Taux de change BCE du {jour.isoformat()} enregistrés.")
    elif args.action == "veille":
        changees = veille.verifier(args.parametres, aujourd_hui)
        if changees:
            for s in changees:
                print(f"A VALIDER : {s.concerne} ({s.url})")
        else:
            print("Aucun changement détecté sur les pages officielles.")
    else:
        if args.observations is None:
            parser.error("transport : indiquer le fichier JSON des observations")
        brut = json.loads(args.observations.read_text(encoding="utf-8"))
        obs = [transport.Observation(o["pays"], Decimal(str(o["montant_ht"])), date.fromisoformat(o["jour"])) for o in brut]
        resultat = transport.mettre_a_jour(args.parametres, obs, aujourd_hui)
        print(f"Forfaits mis à jour : {resultat or 'pas assez d observations'}")


if __name__ == "__main__":
    main()
