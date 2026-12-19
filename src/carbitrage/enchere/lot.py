from __future__ import annotations

import re
from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal
from typing import Callable

from ..collecte import autoscout24, calage
from ..collecte.annonce import Annonce
from ..collecte.cote import ajuster
from ..collecte.revente import _norme
from .calcul import FraisSalle, enchere_max, marge

CARBURANTS_NOMS = {"essence": "Essence", "diesel": "Diesel", "hybride": "Hybride", "electrique": "Electrique",
                   "gaz": "GPL"}


@dataclass(frozen=True)
class Lot:
    categorie: str
    id_marque: int
    id_modele: int
    marque: str
    modele: str
    immat: date
    km: int
    version: str = ""
    carburant: str | None = None  # clé de recherche.moteur.CARBURANTS
    boite: str | None = None  # « automatique » ou « manuelle »
    carrosserie: str | None = None
    kw: int | None = None
    tva_sur_marge: bool = True
    marge_visee: Decimal = Decimal("2000")
    frais: FraisSalle = FraisSalle()
    salle: str = ""

    @classmethod
    def depuis_dict(cls, d: dict) -> "Lot":
        from ..recherche.moteur import BOITES, CARBURANTS, CARROSSERIES
        entier = lambda v: int(re.sub(r"\D", "", str(v))) if v not in (None, "") and re.search(r"\d", str(v)) else None
        montant = lambda v, defaut: Decimal(str(v).replace(",", ".").replace(" ", "")) if v not in (None, "") else defaut
        categorie = d.get("categorie") if d.get("categorie") in autoscout24.CHEMINS else "voiture"
        annee, mois = entier(d.get("annee")), entier(d.get("mois")) or 6
        km = entier(d.get("km"))
        if not (entier(d.get("id_marque")) and entier(d.get("id_modele"))):
            raise ValueError("Choisissez la marque et le modèle du lot.")
        if not annee or km is None:
            raise ValueError("Indiquez l'année de mise en circulation et le kilométrage du lot.")
        f = FraisSalle()
        return cls(
            categorie=categorie, id_marque=entier(d["id_marque"]), id_modele=entier(d["id_modele"]),
            marque=str(d.get("marque") or ""), modele=str(d.get("modele") or ""),
            immat=date(annee, min(max(mois, 1), 12), 1), km=km, version=str(d.get("version") or "")[:120],
            carburant=d.get("carburant") if d.get("carburant") in CARBURANTS else None,
            boite=d.get("boite") if d.get("boite") in BOITES else None,
            carrosserie=d.get("carrosserie") if d.get("carrosserie") in CARROSSERIES.get(categorie, {}) else None,
            kw=entier(d.get("kw")), tva_sur_marge=d.get("tva") != "recuperable",
            marge_visee=montant(d.get("marge_visee"), Decimal("2000")),
            frais=FraisSalle(pourcentage=montant(d.get("frais_pct"), f.pourcentage * 100) / 100,
                             fixes=montant(d.get("frais_fixes"), f.fixes),
                             transport=montant(d.get("transport"), f.transport),
                             preparation=montant(d.get("preparation"), f.preparation)),
            salle=str(d.get("salle") or "")[:60],
        )

    def annonce(self) -> Annonce:
        boite = {"automatique": "Automatique", "manuelle": "Manuelle"}.get(self.boite or "")
        return Annonce(source="enchere", id_source="lot", url="", pays="FR", marque=self.marque, modele=self.modele,
                       prix=Decimal(1), devise="EUR", kilometrage=self.km, date_premiere_immat=self.immat,
                       vendeur_pro=True, version=self.version, energie=CARBURANTS_NOMS.get(self.carburant or ""),
                       boite=boite, puissance_kw=self.kw, electrique=self.carburant == "electrique", categorie=self.categorie,
                       id_marque=self.id_marque, id_modele=self.id_modele)


def conseiller(lot: Lot, jour: date, collecter: Callable[[str, autoscout24.Criteres, int], list],
               pages_france: int = 6) -> dict:
    from ..recherche.moteur import BOITES, CARBURANTS, CARROSSERIES
    crit = autoscout24.Criteres(
        prix_min=1000, annee_min=lot.immat.year - 3, categorie=lot.categorie, id_marque=lot.id_marque,
        id_modele=lot.id_modele, carburant=CARBURANTS.get(lot.carburant or ""), boite=BOITES.get(lot.boite or ""),
        carrosserie=CARROSSERIES.get(lot.categorie, {}).get(lot.carrosserie or ""))
    refs = collecter("FR", crit, pages_france)
    cote = ajuster(refs, jour)
    if cote is None:
        raise ValueError(f"Seulement {len(refs)} annonces françaises de ce modèle : pas assez pour une cote fiable.")
    a = lot.annonce()
    e = cote.estimer(a)
    f, n = calage.facteur(cote, (_norme(a.marque), _norme(a.modele))) if a.marque else (1.0, 0)
    if n >= calage.VENTES_MIN:
        e = replace(e, prix_ttc=Decimal(round(float(e.prix_ttc) * f)), bas=Decimal(round(float(e.bas) * f)),
                    haut=Decimal(round(float(e.haut) * f)), ventes=n)
    prudente = enchere_max(e.bas, lot.marge_visee, lot.frais, lot.tva_sur_marge)
    probable = enchere_max(e.prix_ttc, lot.marge_visee, lot.frais, lot.tva_sur_marge)
    m = lambda adj, rev: float(marge(adj, rev, lot.frais, lot.tva_sur_marge))
    return {
        "mode": "enchere",
        "lot": {**{k: v for k, v in lot.__dict__.items() if k not in ("frais", "immat", "marge_visee")},
                "immat": lot.immat.isoformat(), "marge_visee": float(lot.marge_visee),
                "frais": {k: float(v) for k, v in lot.frais.__dict__.items()}},
        "revente": {"bas": float(e.bas), "prix": float(e.prix_ttc), "haut": float(e.haut),
                    "references": e.nb_comparables, "ventes_calage": e.ventes, "precision": e.precision},
        "enchere_max_prudente": float(prudente),
        "enchere_max_probable": float(probable),
        "marges_a_la_prudente": {"bas": m(prudente, e.bas), "prix": m(prudente, e.prix_ttc), "haut": m(prudente, e.haut)},
        "cout_a_la_prudente": float(prudente * (1 + lot.frais.pourcentage) + lot.frais.fixes + lot.frais.transport
                                    + lot.frais.preparation),
    }
