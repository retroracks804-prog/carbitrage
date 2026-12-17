"""Calcule la fiche de marge d'un véhicule décrit dans un fichier JSON.

Usage :
    python -m carbitrage.marge exemples/golf_allemagne.json
    python -m carbitrage.marge vehicule.json --bareme parametres/baremes/2026-01-01.json \
        --date 2026-12-17 --transport 750
"""

from __future__ import annotations

import argparse
import json
from datetime import date
from decimal import Decimal
from pathlib import Path

from .calcul import calculer_marge
from .modeles import FicheMarge, RegimeVendeur, TypeVendeur, Vehicule
from .parametres import Parametres, charger, charger_pour_date

DOSSIER_PARAMETRES = Path(__file__).resolve().parents[3] / "parametres"

LIBELLES_REGIME = {
    "recuperable": "TVA récupérable",
    "marge": "TVA sur marge",
    "neuf_fiscal": "Neuf au sens fiscal",
    "import": "Import hors UE",
}


def lire_vehicule(chemin: Path) -> Vehicule:
    d = json.loads(chemin.read_text(encoding="utf-8"))
    return Vehicule(
        prix_achat=Decimal(str(d["prix_achat"])),
        devise=d.get("devise", "EUR"),
        prix_affiche_ht=bool(d.get("prix_affiche_ht", False)),
        pays_origine=d["pays_origine"],
        type_vendeur=TypeVendeur(d["type_vendeur"]),
        regime_vendeur=RegimeVendeur(d["regime_vendeur"]) if d.get("regime_vendeur") else None,
        date_premiere_immat=date.fromisoformat(d["date_premiere_immat"]),
        kilometrage=int(d["kilometrage"]),
        puissance_fiscale=int(d["puissance_fiscale"]),
        co2_g_km=d.get("co2_g_km"),
        electrique=bool(d.get("electrique", False)),
        region_immatriculation=d.get("region_immatriculation"),
        prix_revente_ttc=Decimal(str(d["prix_revente_ttc"])),
    )


def euros(x: Decimal) -> str:
    entier, _, dec = f"{x:.2f}".partition(".")
    signe = "-" if entier.startswith("-") else ""
    entier = entier.lstrip("-")
    groupes = []
    while entier:
        groupes.insert(0, entier[-3:])
        entier = entier[:-3]
    return f"{signe}{' '.join(groupes)},{dec} €"


def afficher(f: FicheMarge, p: Parametres) -> str:
    t = 1 + p.taux_tva_france

    def ligne(libelle: str, ht: Decimal, ttc: Decimal | None = None) -> str:
        texte = f"  {libelle:<28}{euros(ht):>14} HT"
        if ttc is not None:
            texte += f"   (TTC {euros(ttc)})"
        return texte

    lignes = [
        f"Régime : {LIBELLES_REGIME[f.regime.value]}",
        "",
        "Coût de revient",
        ligne("Achat", f.achat_ht, f.achat_ttc),
        ligne("Transport", f.transport_ht, f.transport_ht * t),
        ligne("Douane", f.douane),
        ligne("Documents", f.documents_ht, f.documents_ht * t),
    ]
    if not f.taxes_refacturees:
        lignes += [ligne("Carte grise (taxe)", f.carte_grise), ligne("Malus (taxe)", f.malus)]
    lignes += [
        ligne("Total", f.cout_revient_ht),
        "",
        "Revente",
        ligne("Revente estimée", f.revente_ht, f.revente_ttc),
        f"  {'dont TVA due':<28}{euros(f.tva_due_revente):>14}",
        "",
        ligne("MARGE NETTE", f.marge_nette_ht),
    ]
    if f.taxes_refacturees:
        lignes += [
            "",
            "Refacturé au client (taxes, hors TVA)",
            f"  {'Carte grise':<28}{euros(f.carte_grise):>14}",
            f"  {'Malus':<28}{euros(f.malus):>14}",
            f"  {'Prix total client':<28}{euros(f.prix_client_ttc):>14} TTC",
        ]
    if f.alertes:
        lignes += ["", "Alertes"] + [f"  - {a}" for a in f.alertes]
    return "\n".join(lignes)


def main() -> None:
    parser = argparse.ArgumentParser(description="Fiche de marge Carbitrage")
    parser.add_argument("vehicule", type=Path)
    parser.add_argument("--parametres", type=Path, default=DOSSIER_PARAMETRES, help="dossier des barèmes")
    parser.add_argument("--bareme", type=Path, default=None, help="forcer un fichier de barème précis")
    parser.add_argument("--date", type=date.fromisoformat, default=date.today())
    parser.add_argument("--transport", type=Decimal, default=None, help="forfait transport HT du marchand")
    parser.add_argument("--taxes-refacturees", action="store_true",
                        help="carte grise et malus refacturés au client final")
    args = parser.parse_args()

    p = charger(args.bareme) if args.bareme else charger_pour_date(args.parametres, args.date)
    fiche = calculer_marge(lire_vehicule(args.vehicule), p, args.date, args.transport, args.taxes_refacturees)
    print(afficher(fiche, p))


if __name__ == "__main__":
    main()
