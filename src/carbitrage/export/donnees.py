"""Transforme les affaires classées en un fichier JSON lu par le site.

Le fichier ne contient aucune donnée personnelle de vendeur : seulement
l'annonce (véhicule, prix, lien) et le calcul de Carbitrage.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from ..collecte.classement import Affaire

ORDRE_PRECISION = ("fine", "moyenne", "large")


def _n(x: Decimal | None) -> float | None:
    return None if x is None else float(x)


def affaire_vers_dict(af: Affaire, libelle: str) -> dict:
    a, e, f = af.annonce, af.estimation, af.fiche
    return {
        "id": hashlib.sha1(f"{a.source}:{a.id_source}".encode()).hexdigest()[:12],
        "recherche": libelle,
        "categorie": a.categorie,
        "marque": a.marque,
        "modele": a.modele,
        "version": a.version,
        "pays": a.pays,
        "immat": a.date_premiere_immat.isoformat(),
        "km": a.kilometrage,
        "energie": a.energie,
        "boite": a.boite,
        "kw": a.puissance_kw,
        "co2": a.co2_g_km,
        "vendeur_pro": a.vendeur_pro,
        "source": a.source,
        "url": a.url,
        "regime": f.regime.value,
        "achat_ht": _n(f.achat_ht),
        "achat_ttc": _n(f.achat_ttc),
        "transport_ht": _n(f.transport_ht),
        "douane": _n(f.douane),
        "documents_ht": _n(f.documents_ht),
        "carte_grise": _n(f.carte_grise),
        "malus": _n(f.malus),
        "cout_revient_ht": _n(f.cout_revient_ht),
        "revente_ttc": _n(f.revente_ttc),
        "revente_ht": _n(f.revente_ht),
        "tva_due": _n(f.tva_due_revente),
        "marge_ht": _n(f.marge_nette_ht),
        "prix_client_ttc": _n(f.prix_client_ttc),
        "precision": e.precision,
        "comparables": e.nb_comparables,
        "revente_bas": _n(e.bas),
        "revente_haut": _n(e.haut),
        "alertes": [x for x in f.alertes if not x.startswith("Barèmes provisoires")],
    }


def exporter(
    resultats: list[tuple[str, list[Affaire], int]],
    chemin: Path,
    precision_min: str = "moyenne",
    baremes_provisoires: bool = True,
    maintenant: datetime | None = None,
) -> dict:
    """resultats : (libellé de la recherche, affaires classées, nombre d'annonces collectées)."""
    limite = ORDRE_PRECISION.index(precision_min)
    affaires, vus = [], set()
    for libelle, liste, _ in resultats:
        for af in liste:
            if ORDRE_PRECISION.index(af.estimation.precision) > limite or af.fiche.marge_nette_ht <= 0:
                continue  # revente trop imprécise, ou pas d'affaire du tout
            d = affaire_vers_dict(af, libelle)
            if d["id"] not in vus:
                vus.add(d["id"])
                affaires.append(d)
    affaires.sort(key=lambda d: -d["marge_ht"])
    contenu = {
        "mis_a_jour": (maintenant or datetime.now(timezone.utc)).isoformat(timespec="minutes"),
        "baremes_provisoires": baremes_provisoires,
        "recherches": [
            {"libelle": l, "collectees": n, "chiffrees": len(liste)} for l, liste, n in resultats
        ],
        "affaires": affaires,
    }
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(json.dumps(contenu, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return contenu
