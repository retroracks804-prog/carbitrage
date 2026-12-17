"""Lance les balayages de recherches.json et écrit les données du site.

    python -m carbitrage.export [--config recherches.json] [--sortie site/data/affaires.json]

Un balayage parcourt toutes les marques d'un type de véhicule (voitures,
utilitaires, motos) par tranches de prix, dans chaque pays d'achat. Les
modèles les plus présents sont ensuite comparés aux annonces françaises du
même modèle pour estimer la revente et la marge.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

from ..collecte import autoscout24
from ..collecte.__main__ import DOSSIER_PARAMETRES, collecter
from ..collecte.classement import classer
from ..marge.parametres import Parametres, charger_pour_date
from .donnees import exporter

RACINE = DOSSIER_PARAMETRES.parent


def balayer(b: dict, conf: dict, p: Parametres, jour: date) -> tuple[str, list, int]:
    annee_min = b.get("annee_min", conf.get("annee_min"))
    annonces, vues = [], set()
    for pays in b.get("pays", conf["pays_achat"]):
        for bas, haut in b["tranches_prix"]:
            c = autoscout24.Criteres(prix_min=bas, prix_max=haut, annee_min=annee_min,
                                     km_max=b.get("km_max"), categorie=b["categorie"])
            for a in collecter(pays, c, b.get("pages", 3)):
                if a.id_source not in vues:
                    vues.add(a.id_source)
                    annonces.append(a)

    par_modele = defaultdict(list)
    for a in annonces:
        if a.id_marque and a.id_modele:
            par_modele[(a.id_marque, a.id_modele)].append(a)
    retenus = Counter({k: len(v) for k, v in par_modele.items()}).most_common(b.get("modeles_max", 20))

    affaires = []
    for (id_marque, id_modele), _ in retenus:
        refs = collecter("FR", autoscout24.Criteres(prix_min=1000, annee_min=(annee_min or 2000) - 1,
                                                    categorie=b["categorie"], id_marque=id_marque,
                                                    id_modele=id_modele), conf.get("pages_france", 3))
        trouvees, _ = classer(par_modele[(id_marque, id_modele)], refs, p, jour, taxes_refacturees=True)
        affaires += trouvees
    affaires.sort(key=lambda af: -af.fiche.marge_nette_ht)
    print(f"{b['libelle']} : {len(annonces)} annonces, {len(retenus)} modèles comparés, {len(affaires)} chiffrées")
    return b["libelle"], affaires, len(annonces)


def main() -> None:
    parser = argparse.ArgumentParser(description="Données du site Carbitrage")
    parser.add_argument("--config", type=Path, default=RACINE / "recherches.json")
    parser.add_argument("--sortie", type=Path, default=RACINE / "site" / "data" / "affaires.json")
    args = parser.parse_args()

    conf = json.loads(args.config.read_text(encoding="utf-8"))
    jour = date.today()
    p = charger_pour_date(DOSSIER_PARAMETRES, jour)
    resultats = [balayer(b, conf, p, jour) for b in conf["balayages"]]
    contenu = exporter(resultats, args.sortie, conf.get("precision_min", "moyenne"), p.provisoire)
    print(f"{len(contenu['affaires'])} affaires écrites dans {args.sortie}")


if __name__ == "__main__":
    main()
