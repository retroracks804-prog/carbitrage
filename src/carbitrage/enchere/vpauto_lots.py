"""Lots VPauto à venir, chiffrés : revente estimée en France et enchère max conseillée.

    python -m carbitrage.enchere.vpauto_lots --sortie encheres.json

Les prix VPauto incluent les frais de vente : l'enchère max est donc exprimée
« frais de vente inclus », comme sur le site de la salle. Pour un lot à TVA
récupérable, le prix affiché est TTC (« la TVA est comprise dans le prix de
vente ») et récupérable par le marchand. Dans les deux régimes, le plafond vaut
revente basse − 1,2 × (transport + remise en état + marge visée) − frais de
dossier TTC (200 €, 285 € pour un électrique), arrondi à la centaine inférieure.
"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from dataclasses import replace
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path

from ..collecte import autoscout24, calage, vpauto
from ..collecte.__main__ import collecter
from ..collecte.annonce import Annonce
from ..collecte.autoscout24 import ETAT_DOUTEUX
from ..collecte.cote import ajuster
from ..collecte.revente import _norme
from .calcul import FraisSalle
from .catalogue_vpauto import trouver

MARGE_DEFAUT = Decimal(2000)
FRAIS = FraisSalle(pourcentage=Decimal(0), fixes=Decimal(0), transport=Decimal(250))  # frais de vente inclus
CH_EN_KW = Decimal("0.7355")


def _annonce(lot: vpauto.Lot, marque: str, modele: str, ids: tuple[int, int]) -> Annonce:
    return Annonce(source="vpauto", id_source=lot.id, url=lot.url, pays="FR", marque=marque, modele=modele,
                   prix=lot.prix_bas, devise="EUR", kilometrage=lot.km,
                   date_premiere_immat=lot.immat or date(lot.annee, 6, 1), vendeur_pro=True, version=lot.titre,
                   energie=lot.energie, boite=lot.boite,
                   puissance_kw=int(lot.puissance_ch * CH_EN_KW) if lot.puissance_ch else None,
                   electrique=bool(lot.energie and "lectri" in lot.energie.lower()),
                   id_marque=ids[0], id_modele=ids[1])


def plafond(revente_bas: Decimal, lot: vpauto.Lot, marge: Decimal = MARGE_DEFAUT,
            transport: Decimal = FRAIS.transport, preparation: Decimal = Decimal(0)) -> Decimal:
    x = revente_bas - Decimal("1.2") * (transport + preparation + marge) - lot.frais_dossier
    return max(Decimal(0), (x / 100).to_integral_value(rounding="ROUND_FLOOR") * 100)


def couvert(lot: vpauto.Lot, refs: list[Annonce], voisines: int = 5) -> bool:
    """La cote n'extrapole pas : il faut des annonces françaises de la même époque et du même kilométrage."""
    if lot.km < 1000 and lot.annee < date.today().year - 1:  # kilométrage non renseigné
        return False
    proches = [a for a in refs if abs(a.date_premiere_immat.year - lot.annee) <= 1]
    if len(proches) < voisines:
        return False
    kms = sorted(a.kilometrage for a in proches)
    return kms[0] * 0.5 - 5000 <= lot.km <= kms[-1] * 1.15 + 5000


def chiffrer(lots: list[vpauto.Lot], jour: date, collecter=collecter, detailler=vpauto.detailler,
             details_max: int = 150, pages_france: int = 4) -> dict:
    groupes: dict[tuple, list] = defaultdict(list)
    inconnus = hors_champ = 0
    for lot in lots:
        t = trouver(lot.marque, lot.titre)
        if t is None:
            inconnus += 1
            continue
        groupes[t + ("utilitaire" if lot.utilitaire else "voiture",)].append(lot)
    chiffres = []
    for (id_marque, marque, id_modele, modele, categorie), groupe in groupes.items():
        crit = autoscout24.Criteres(prix_min=1000, annee_min=min(l.annee for l in groupe) - 3,
                                    id_marque=id_marque, id_modele=id_modele, categorie=categorie)
        refs = collecter("FR", crit, pages_france)
        cote = ajuster(refs, jour)
        if cote is None:
            continue
        f, n = calage.facteur(cote, (_norme(marque), _norme(modele)))
        f = f if n >= calage.VENTES_MIN else 1.0
        for lot in groupe:
            if couvert(lot, refs):
                chiffres.append([lot, marque, modele, (id_marque, id_modele), cote, f, n])
            else:
                hors_champ += 1

    def estimer(lot, marque, modele, ids, cote, f):
        e = cote.estimer(_annonce(lot, marque, modele, ids))
        return replace(e, prix_ttc=Decimal(round(float(e.prix_ttc) * f)), bas=Decimal(round(float(e.bas) * f)),
                       haut=Decimal(round(float(e.haut) * f)))

    # premier tri sur la liste, puis fiche détaillée des lots les plus prometteurs
    for c in chiffres:
        c.append(estimer(*c[:6]))
    chiffres.sort(key=lambda c: float(plafond(c[7].bas, c[0]) - c[0].prix_haut), reverse=True)
    for c in chiffres[:details_max]:
        try:
            c[0] = detailler(c[0])
            c[7] = estimer(*c[:6])
        except Exception as erreur:  # fiche indisponible : on garde l'estimation de la liste
            print(f"[vpauto] fiche {c[0].id} : {erreur}")

    sortie = []
    for lot, marque, modele, ids, cote, f, n, e in chiffres:
        # contrôle croisé avec la cote publiée par la salle
        ecart_cote = float(e.prix_ttc / lot.cote_salle - 1) if lot.cote_salle else None
        sortie.append({
            "id": lot.id, "url": lot.url, "salle": "VPauto", "marque": marque, "modele": modele, "titre": lot.titre,
            "annee": lot.annee, "km": lot.km, "photo": lot.photo, "statut": lot.statut,
            "prix_bas": float(lot.prix_bas), "prix_haut": float(lot.prix_haut),
            "date_vente": lot.date_vente.isoformat() if lot.date_vente else None,
            "energie": lot.energie, "boite": lot.boite, "tva_recuperable": lot.tva_recuperable,
            "observations": lot.observations, "douteux": bool(ETAT_DOUTEUX.search(lot.observations or "")),
            "detaille": lot.immat is not None,
            "revente": {"bas": float(e.bas), "prix": float(e.prix_ttc), "haut": float(e.haut),
                        "references": e.nb_comparables, "precision": e.precision,
                        "ventes_calage": n if f != 1.0 else 0},
            "cote_salle": float(lot.cote_salle) if lot.cote_salle else None, "ecart_cote": ecart_cote,
            "a_verifier": ecart_cote is not None and abs(ecart_cote) > 0.25,
            "frais_dossier": float(lot.frais_dossier), "utilitaire": lot.utilitaire,
            "enchere_max": float(plafond(e.bas, lot)), "marge_visee": float(MARGE_DEFAUT), "transport": float(FRAIS.transport),
        })
    sortie.sort(key=lambda x: x["enchere_max"] - x["prix_haut"], reverse=True)
    return {"genere_le": datetime.now(timezone.utc).isoformat(timespec="minutes"), "salle": "VPauto",
            "lots_vus": len(lots), "modeles_inconnus": inconnus, "hors_champ": hors_champ, "lots": sortie}


def main() -> None:
    p = argparse.ArgumentParser(description="Lots VPauto chiffrés")
    p.add_argument("--sortie", type=Path, required=True)
    p.add_argument("--pages", type=int, default=40)
    p.add_argument("--details", type=int, default=250)
    args = p.parse_args()
    lots = [l for l in vpauto.lister(args.pages) if l.statut != "adjuge"]
    print(f"{len(lots)} lots à venir lus sur VPauto")
    resultat = chiffrer(lots, date.today(), details_max=args.details)
    args.sortie.write_text(json.dumps(resultat, ensure_ascii=False) + "\n", encoding="utf-8")
    bons = sum(1 for l in resultat["lots"] if l["enchere_max"] > l["prix_haut"] and not l["douteux"])
    print(f"{len(resultat['lots'])} lots chiffrés, {bons} avec une enchère max au-dessus de l'estimation -> {args.sortie}")


if __name__ == "__main__":
    main()
