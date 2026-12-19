"""Passage quotidien du suivi des ventes.

    python -m carbitrage.suivi --dossier suivi [--config suivi.json]
"""

from __future__ import annotations

import argparse
import json
import time
from datetime import date
from pathlib import Path

from ..collecte.__main__ import collecter
from ..collecte.autoscout24 import Criteres
from .base import Suivi, verifier

RACINE = Path(__file__).resolve().parents[3]


def main() -> None:
    parser = argparse.ArgumentParser(description="Suivi des annonces françaises jusqu'à leur retrait")
    parser.add_argument("--dossier", type=Path, required=True)
    parser.add_argument("--config", type=Path, default=RACINE / "suivi.json")
    parser.add_argument("--pause", type=float, default=1.5)
    args = parser.parse_args()
    conf = json.loads(args.config.read_text(encoding="utf-8"))
    jour = date.today()
    s = Suivi.charger(args.dossier)

    nouvelles = 0
    for m in conf["modeles"]:
        c = Criteres(prix_min=1000, annee_min=conf.get("annee_min"), categorie=m.get("categorie", "voiture"),
                     id_marque=m["id_marque"], id_modele=m["id_modele"], plus_recentes=True)
        nouvelles += s.ajouter(collecter("FR", c, conf.get("pages", 1)), jour)

    dues = s.a_controler(jour)[: conf.get("controles_max", 2500)]
    bilan = {"en_ligne": 0, "retiree": 0, "erreur": 0}
    for d in dues:
        etat, prix, publie = verifier(d["url"])
        bilan[etat] += 1
        s.noter(d, etat, prix, publie, jour)
        time.sleep(args.pause)
    s.enregistrer()
    print(f"{nouvelles} nouvelles annonces suivies, {len(dues)} contrôlées {bilan}, "
          f"{len(s.actives)} en cours, {len(s.retirees)} retirées ou abandonnées au total")


if __name__ == "__main__":
    main()
