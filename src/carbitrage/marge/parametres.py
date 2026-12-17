"""Barèmes et paramètres du calcul.

Tout ce qui change avec la loi ou avec le marchand (taux, barèmes, forfaits)
vit ici, pas dans le code du calcul. Les paramètres se chargent depuis un
fichier JSON (voir parametres/exemple.json).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from pathlib import Path

PAYS_UE = frozenset(
    "AT BE BG CY CZ DE DK EE ES FI FR GR HR HU IE IT LT LU LV MT NL PL PT RO SE SI SK".split()
)


@dataclass(frozen=True)
class Parametres:
    taux_tva_france: Decimal
    taux_tva_pays: dict[str, Decimal]  # taux normal du pays d'origine, pour retrouver un HT
    taux_change: dict[str, Decimal]  # 1 unité de devise = x euros
    transport_par_pays: dict[str, Decimal]  # forfait HT par défaut, modifiable par le marchand
    documents_import_ht: Decimal  # certificat de conformité et formalités
    taux_douane_par_pays: dict[str, Decimal]  # pays hors UE uniquement
    taux_douane_defaut: Decimal
    carte_grise_tarif_cv: dict[str, Decimal]  # €/CV par région
    carte_grise_tarif_cv_defaut: Decimal
    carte_grise_frais_fixes: Decimal  # taxe fixe + redevance d'acheminement
    regions_exonerant_electrique: frozenset[str]
    malus_bareme: dict[int, Decimal]  # g CO2/km -> montant
    malus_decote_par_an: Decimal  # réduction par période de 12 mois entamée
    neuf_fiscal_mois: int
    neuf_fiscal_km: int
    provisoire: bool = False  # True tant que les barèmes ne sont pas validés
    pays_ue: frozenset[str] = field(default=PAYS_UE)

    def est_hors_ue(self, pays: str) -> bool:
        return pays.upper() not in self.pays_ue


def _decimaux(d: dict) -> dict:
    return {k: Decimal(str(v)) for k, v in d.items()}


def charger(chemin: str | Path) -> Parametres:
    """Charge un fichier de barème unique."""
    return _depuis_dict(json.loads(Path(chemin).read_text(encoding="utf-8")))


# Fichiers tenus à jour automatiquement (taux de change, transport observé) :
# ils complètent ou remplacent les valeurs du barème en vigueur.
SURCHARGES_AUTO = ("taux_change", "transport_par_pays")


def bareme_en_vigueur(dossier: str | Path, jour: date) -> Path:
    """Le barème le plus récent dont la date d'effet est passée.

    Les barèmes vivent dans <dossier>/baremes/AAAA-MM-JJ.json, nommés par
    leur date d'effet : un changement de loi = un nouveau fichier.
    """
    fichiers = sorted(Path(dossier, "baremes").glob("*.json"))
    candidats = [f for f in fichiers if date.fromisoformat(f.stem) <= jour]
    if not candidats:
        raise ValueError(f"Aucun barème en vigueur au {jour.isoformat()}.")
    return candidats[-1]


def charger_pour_date(dossier: str | Path, jour: date) -> Parametres:
    """Barème en vigueur à cette date, complété par les mises à jour automatiques."""
    brut = json.loads(bareme_en_vigueur(dossier, jour).read_text(encoding="utf-8"))
    for nom in SURCHARGES_AUTO:
        auto = Path(dossier, "auto", f"{nom}.json")
        if auto.exists():
            valeurs = json.loads(auto.read_text(encoding="utf-8"))["valeurs"]
            brut[nom] = {**brut.get(nom, {}), **valeurs}
    return _depuis_dict(brut)


def _depuis_dict(brut: dict) -> Parametres:
    return Parametres(
        taux_tva_france=Decimal(str(brut["taux_tva_france"])),
        taux_tva_pays=_decimaux(brut["taux_tva_pays"]),
        taux_change=_decimaux(brut["taux_change"]),
        transport_par_pays=_decimaux(brut["transport_par_pays"]),
        documents_import_ht=Decimal(str(brut["documents_import_ht"])),
        taux_douane_par_pays=_decimaux(brut.get("taux_douane_par_pays", {})),
        taux_douane_defaut=Decimal(str(brut["taux_douane_defaut"])),
        carte_grise_tarif_cv=_decimaux(brut.get("carte_grise_tarif_cv", {})),
        carte_grise_tarif_cv_defaut=Decimal(str(brut["carte_grise_tarif_cv_defaut"])),
        carte_grise_frais_fixes=Decimal(str(brut["carte_grise_frais_fixes"])),
        regions_exonerant_electrique=frozenset(brut.get("regions_exonerant_electrique", [])),
        malus_bareme={int(k): Decimal(str(v)) for k, v in brut["malus_bareme"].items()},
        malus_decote_par_an=Decimal(str(brut["malus_decote_par_an"])),
        neuf_fiscal_mois=int(brut["neuf_fiscal_mois"]),
        neuf_fiscal_km=int(brut["neuf_fiscal_km"]),
        provisoire=bool(brut.get("provisoire", False)),
    )
