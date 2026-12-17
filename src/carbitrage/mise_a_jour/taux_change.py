"""Taux de change quotidiens de la Banque centrale européenne.

Les taux de référence de la BCE sont publiés chaque jour ouvré. Ils ne
demandent aucune validation humaine : ils sont appliqués directement.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Callable

from .commun import ecrire_auto, telecharger

URL_BCE = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml"


def analyser_bce(xml: str) -> tuple[date, dict[str, Decimal]]:
    """La BCE donne « 1 EUR = x devise » ; on stocke « 1 devise = y EUR »."""
    racine = ET.fromstring(xml)
    jour = None
    taux: dict[str, Decimal] = {}
    for el in racine.iter():
        if not el.tag.endswith("Cube"):
            continue
        if "time" in el.attrib:
            jour = date.fromisoformat(el.attrib["time"])
        if "currency" in el.attrib:
            taux[el.attrib["currency"]] = (Decimal(1) / Decimal(el.attrib["rate"])).quantize(
                Decimal("0.000001")
            )
    if jour is None or not taux:
        raise ValueError("Flux BCE illisible : aucune date ou aucun taux trouvé.")
    return jour, taux


def mettre_a_jour(dossier: str | Path, lire: Callable[[str], str] = telecharger) -> date:
    jour, taux = analyser_bce(lire(URL_BCE))
    ecrire_auto(dossier, "taux_change", taux, source=URL_BCE, jour=jour)
    return jour
