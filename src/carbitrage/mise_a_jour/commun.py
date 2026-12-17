from __future__ import annotations

import json
import urllib.request
from datetime import date
from decimal import Decimal
from pathlib import Path

AGENT = "Carbitrage-mise-a-jour/0.1"


def telecharger(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": AGENT})
    with urllib.request.urlopen(req, timeout=30) as rep:
        return rep.read().decode("utf-8", errors="replace")


def ecrire_auto(dossier: str | Path, nom: str, valeurs: dict[str, Decimal], source: str, jour: date) -> Path:
    """Écrit <dossier>/auto/<nom>.json, lu par charger_pour_date()."""
    chemin = Path(dossier, "auto", f"{nom}.json")
    chemin.parent.mkdir(parents=True, exist_ok=True)
    contenu = {
        "mis_a_jour_le": jour.isoformat(),
        "source": source,
        "valeurs": {k: str(v) for k, v in sorted(valeurs.items())},
    }
    chemin.write_text(json.dumps(contenu, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return chemin
