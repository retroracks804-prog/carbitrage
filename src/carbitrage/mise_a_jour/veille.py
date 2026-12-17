"""Veille sur les pages officielles des barèmes (malus, carte grise, TVA).

Les montants fixés par la loi ne sont jamais appliqués automatiquement : une
page mal lue fausserait toutes les marges. La veille détecte qu'une page
officielle a changé et dépose une alerte dans <dossier>/a_valider/. Le
comptable vérifie, puis crée le nouveau barème daté dans <dossier>/baremes/.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Callable

from .commun import telecharger


@dataclass(frozen=True)
class Source:
    nom: str
    url: str
    concerne: str


def charger_sources(dossier: str | Path) -> list[Source]:
    brut = json.loads(Path(dossier, "sources_veille.json").read_text(encoding="utf-8"))
    return [Source(s["nom"], s["url"], s["concerne"]) for s in brut["sources"] if s.get("url")]


def texte_utile(html: str) -> str:
    """Texte visible de la page, sans scripts ni balises : évite les fausses alertes."""
    html = re.sub(r"(?is)<(script|style|noscript)[^>]*>.*?</\1>", " ", html)
    texte = re.sub(r"(?s)<[^>]+>", " ", html)
    return re.sub(r"\s+", " ", texte).strip()


def empreinte(html: str) -> str:
    return hashlib.sha256(texte_utile(html).encode("utf-8")).hexdigest()


def verifier(
    dossier: str | Path,
    aujourd_hui: date,
    lire: Callable[[str], str] = telecharger,
) -> list[Source]:
    """Retourne les sources qui ont changé depuis le dernier passage."""
    dossier = Path(dossier)
    etat_chemin = dossier / "auto" / "veille_etat.json"
    etat = json.loads(etat_chemin.read_text(encoding="utf-8")) if etat_chemin.exists() else {}
    changees: list[Source] = []

    for source in charger_sources(dossier):
        try:
            nouvelle = empreinte(lire(source.url))
        except Exception as erreur:  # une page injoignable ne bloque pas les autres
            _alerte(dossier, source, aujourd_hui, f"Page injoignable : {erreur}")
            continue
        ancienne = etat.get(source.nom)
        if ancienne is not None and ancienne != nouvelle:
            changees.append(source)
            _alerte(dossier, source, aujourd_hui, "La page officielle a changé : vérifier le barème.")
        etat[source.nom] = nouvelle

    etat_chemin.parent.mkdir(parents=True, exist_ok=True)
    etat_chemin.write_text(json.dumps(etat, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return changees


def _alerte(dossier: Path, source: Source, jour: date, message: str) -> None:
    chemin = dossier / "a_valider" / f"{jour.isoformat()}-{source.nom}.json"
    chemin.parent.mkdir(parents=True, exist_ok=True)
    contenu = {"date": jour.isoformat(), "source": source.nom, "url": source.url,
               "concerne": source.concerne, "message": message}
    chemin.write_text(json.dumps(contenu, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
