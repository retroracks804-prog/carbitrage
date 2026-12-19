"""Retrouve la marque et le modèle AutoScout24 d'un lot VPauto, pour en calculer la cote."""

from __future__ import annotations

import json
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

CATALOGUE = Path(__file__).resolve().parents[3] / "site" / "catalogue.json"


def norme(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


@lru_cache(maxsize=1)
def _index() -> dict[str, tuple[int, str, list[tuple[str, int, str]]]]:
    d = json.loads(CATALOGUE.read_text(encoding="utf-8"))
    index = {}
    for m in d["categories"]["voiture"]:
        modeles = sorted(((norme(x["nom"]), x["id"], x["nom"]) for x in m["modeles"]), key=lambda x: -len(x[0]))
        index[norme(m["nom"]).replace(" ", "")] = (m["id"], m["nom"], modeles)
    return index


def trouver(marque: str, titre: str) -> tuple[int, str, int, str] | None:
    """(id marque, nom marque, id modèle, nom modèle) ou None si le modèle n'est pas reconnu."""
    m = _index().get(norme(marque).replace(" ", ""))
    if not m:
        return None
    t = norme(titre)
    t = re.sub(r"^classe ", "", t)
    mots = t.split()
    # d'abord le début du titre, puis (BMW « Serie 3 Touring 320d ») un mot plus loin
    for i, debut in enumerate(" ".join(mots[i:]) for i in range(min(len(mots), 7))):
        for nom, id_modele, affiche in m[2]:
            if i and not (re.search(r"\d", nom) and len(nom) >= 3):
                continue
            # « 535d touring » commence par « 535 » ; « 3008 » ne doit pas matcher « 300 »
            if debut == nom or debut.startswith(nom + " ") or (nom[-1:].isdigit() and re.match(re.escape(nom) + r"[a-z]{1,3}\b", debut)):
                return m[0], m[1], id_modele, affiche
    return None
