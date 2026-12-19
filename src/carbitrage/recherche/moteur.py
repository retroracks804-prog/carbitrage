"""Une recherche à la demande : les annonces d'un modèle dans les pays choisis,
chacune chiffrée (ou la raison pour laquelle elle ne peut pas l'être)."""

from __future__ import annotations

import re
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from typing import Callable

from ..collecte import autoscout24
from ..collecte.classement import classer
from ..export.donnees import affaire_vers_dict, ecartee_vers_dict
from ..marge.parametres import Parametres

PAYS_ACHAT = ("DE", "BE", "NL", "IT", "AT", "ES", "LU")


def slug(texte: str) -> str:
    """« Range Rover Evoque » -> « range-rover-evoque », comme dans les adresses AutoScout24."""
    t = unicodedata.normalize("NFKD", texte).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")


MARQUES_MAX = 25
CARBURANTS = {"essence": "B", "diesel": "D", "hybride": "2,3", "electrique": "E", "gaz": "L,C"}
BOITES = {"automatique": "A", "manuelle": "M"}
CARROSSERIES = {
    "voiture": {"citadine": "1", "berline": "6", "break": "5", "suv": "4", "monospace": "12", "coupe": "3",
                "cabriolet": "2"},
    "utilitaire": {"fourgon": "204,315", "minibus": "12,318", "benne": "316,307", "plateau": "320,321",
                   "frigorifique": "310"},
}


@dataclass
class CriteresRecherche:
    """Marques (identifiants AutoScout24, une ou toute une origine) et, pour une seule
    marque, un modèle facultatif."""
    marques: list[int]
    modele: int | None = None
    categorie: str = "voiture"
    pays: list[str] = field(default_factory=lambda: ["DE", "BE", "NL", "IT"])
    prix_max: int | None = None
    km_max: int | None = None
    annee_min: int | None = None
    pages: int = 2
    carburant: str | None = None  # clé de CARBURANTS
    boite: str | None = None  # clé de BOITES
    carrosserie: str | None = None  # clé de CARROSSERIES[categorie]

    @classmethod
    def depuis_dict(cls, d: dict) -> "CriteresRecherche":
        entier = lambda v: int(re.sub(r"\D", "", str(v))) if v not in (None, "") and re.search(r"\d", str(v)) else None
        categorie = d.get("categorie") if d.get("categorie") in autoscout24.CHEMINS else "voiture"
        pays = [p for p in (d.get("pays") or []) if p in PAYS_ACHAT] or ["DE", "BE", "NL", "IT"]
        marques = [m for m in (entier(x) for x in (d.get("marques") or [])) if m][:MARQUES_MAX]
        if not marques:
            raise ValueError("Choisissez une origine ou une marque.")
        modele = entier(d.get("modele")) if len(marques) == 1 else None
        pages = 2 if len(marques) == 1 else 1  # une origine entière : une page par marque et par pays
        return cls(marques=marques, modele=modele, categorie=categorie, pays=pays,
                   prix_max=entier(d.get("prix_max")), km_max=entier(d.get("km_max")),
                   annee_min=entier(d.get("annee_min")), pages=pages,
                   carburant=d.get("carburant") if d.get("carburant") in CARBURANTS else None,
                   boite=d.get("boite") if d.get("boite") in BOITES else None,
                   carrosserie=d.get("carrosserie") if d.get("carrosserie") in CARROSSERIES.get(categorie, {}) else None)


def lancer(
    c: CriteresRecherche,
    p: Parametres,
    jour: date,
    collecter: Callable[[str, autoscout24.Criteres, int], list],
    modeles_max: int = 20,
    pages_france: int = 4,
) -> dict:
    debut = datetime.now(timezone.utc)
    annonces, vues = [], set()
    filtres = {"carburant": CARBURANTS.get(c.carburant or ""), "boite": BOITES.get(c.boite or ""),
               "carrosserie": CARROSSERIES.get(c.categorie, {}).get(c.carrosserie or "")}
    for marque in c.marques:
        crit = autoscout24.Criteres(prix_max=c.prix_max, prix_min=1000, km_max=c.km_max, annee_min=c.annee_min,
                                    categorie=c.categorie, id_marque=marque, id_modele=c.modele, **filtres)
        for pays in c.pays:
            for a in collecter(pays, crit, c.pages):
                if a.id_source not in vues:
                    vues.add(a.id_source)
                    annonces.append(a)

    # Revente : annonces françaises du même modèle exact (identifiants AutoScout24).
    par_modele = defaultdict(list)
    for a in annonces:
        par_modele[(a.id_marque, a.id_modele)].append(a)
    retenus = [k for k, _ in Counter({k: len(v) for k, v in par_modele.items()}).most_common(modeles_max)]
    resultats = []
    for cle, groupe in par_modele.items():
        if cle not in retenus or None in cle:
            resultats += [ecartee_vers_dict(_ec(a, "modèle non comparé"), "") for a in groupe]
            continue
        refs = collecter("FR", autoscout24.Criteres(prix_min=1000, annee_min=(c.annee_min or 2000) - 1,
                                                    categorie=c.categorie, id_marque=cle[0], id_modele=cle[1],
                                                    **filtres),
                         pages_france)
        affaires, ecartees = classer(groupe, refs, p, jour, taxes_refacturees=True)
        resultats += [affaire_vers_dict(af, "") for af in affaires]
        resultats += [ecartee_vers_dict(ec, "") for ec in ecartees]
    resultats.sort(key=lambda r: (r["marge_ht"] is None, -(r["marge_ht"] or 0)))
    return {
        "criteres": c.__dict__,
        "lancee": debut.isoformat(timespec="seconds"),
        "terminee": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "baremes_provisoires": p.provisoire,
        "collectees": len(annonces),
        "chiffrees": sum(r["marge_ht"] is not None for r in resultats),
        "resultats": resultats,
    }


def _ec(a, raison):
    from ..collecte.classement import Ecartee
    return Ecartee(a, raison)
