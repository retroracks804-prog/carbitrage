"""Construit site/catalogue.json : pour chaque type de véhicule, les marques
classées par origine et la liste de leurs modèles, lues sur AutoScout24.

    python -m carbitrage.catalogue [--sortie site/catalogue.json]

À relancer de temps en temps pour avoir les nouveaux modèles (environ 5 minutes).
"""

from __future__ import annotations

import argparse
import json
import re
import time
from pathlib import Path

from ..collecte.autoscout24 import CHEMINS
from ..mise_a_jour.commun import telecharger
from .origines import ORIGINES, origine_de

RACINE = Path(__file__).resolve().parents[3]
IGNORES = re.compile(r"^(sonstige|andere|others?|autres?)$", re.I)


def taxonomie(html: str) -> dict:
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S)
    if not m:
        raise ValueError("page sans données")
    return json.loads(m.group(1))["props"]["pageProps"]["taxonomy"]


def construire(lire=telecharger, pause_s: float = 2.0) -> dict:
    categories: dict[str, list] = {}
    for categorie, chemin in CHEMINS.items():  # voiture d'abord : les utilitaires reprennent ses modèles
        t = taxonomie(lire(f"https://www.autoscout24.de/{chemin}?cy=D"))
        marques = []
        for m in t["makesSorted"]:
            origine = origine_de(m["label"])
            if not origine:
                continue
            if categorie == "utilitaire":
                # La page des utilitaires ne donne pas les modèles : mêmes identifiants que les voitures.
                voiture = next((x for x in categories["voiture"] if x["id"] == m["value"]), None)
                marques.append({"id": m["value"], "nom": m["label"], "origine": origine,
                                "modeles": voiture["modeles"] if voiture else []})
                continue
            time.sleep(pause_s)
            try:
                tm = taxonomie(lire(f"https://www.autoscout24.de/{chemin}?cy=D&mmmv={m['value']}%7C%7C%7C"))
            except Exception as erreur:  # une marque illisible ne bloque pas le catalogue
                print(f"{categorie} {m['label']} : {erreur}")
                continue
            modeles = sorted(
                ({"id": x["value"], "nom": x["label"]} for x in tm["models"].get(str(m["value"]), [])
                 if not IGNORES.match(x["label"])),
                key=lambda x: x["nom"].lower(),
            )
            if modeles:
                marques.append({"id": m["value"], "nom": m["label"], "origine": origine, "modeles": modeles})
        categories[categorie] = marques
        print(f"{categorie} : {len(marques)} marques, {sum(len(m['modeles']) for m in marques)} modèles")
    return {
        "origines": [{"id": o, "nom": nom} for o, (nom, _) in ORIGINES.items()],
        "categories": categories,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Catalogue des marques et modèles")
    parser.add_argument("--sortie", type=Path, default=RACINE / "site" / "catalogue.json")
    args = parser.parse_args()
    args.sortie.write_text(json.dumps(construire(), ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
