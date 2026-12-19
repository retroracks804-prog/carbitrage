"""Lots aux enchères de VPauto (www.vpauto.fr), pages publiques sans compte.

On lit la liste publique « /vehicule/liste » (autorisée par robots.txt, qui
n'interdit que /vehicle/list en anglais, /imprimer et *.aspx), puis la fiche des
seuls lots intéressants. Rien n'est contourné : client identifié « Carbitrage »,
une page toutes les 2 secondes. Aucune donnée de personne n'est conservée.
Les prix affichés par VPauto incluent les frais de vente.
"""

from __future__ import annotations

import html as _html
import re
import time
import urllib.request
from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal
from typing import Iterator

BASE = "https://www.vpauto.fr"
AGENT = "Carbitrage/0.1"


def telecharger(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept-Language": "fr-FR"})
    with urllib.request.urlopen(req, timeout=30) as rep:
        return rep.read().decode("utf-8", errors="replace")


@dataclass(frozen=True)
class Lot:
    id: str
    url: str
    marque: str
    titre: str  # modèle et version, ex. « 595 1.4 Turbo 16V T-Jet 180 ch BVA5 Competizione »
    annee: int
    km: int
    departement: str
    statut: str  # « estimation », « mise_a_prix » ou « adjuge »
    prix_bas: Decimal  # frais de vente inclus
    prix_haut: Decimal
    photo: str | None = None
    # complétés par la fiche du lot
    immat: date | None = None
    energie: str | None = None
    boite: str | None = None
    puissance_ch: int | None = None
    carrosserie: str | None = None
    genre: str | None = None  # VP, VU...
    tva_recuperable: bool | None = None
    observations: str = ""
    date_vente: date | None = None
    cote_salle: Decimal | None = None  # cote indicative publiée par VPauto
    frais_dossier: Decimal = Decimal(200)  # TTC, payés en plus du prix affiché

    @property
    def utilitaire(self) -> bool:
        return (self.genre or "").upper() in ("VU", "CTTE", "DERIV VP") or bool(UTILITAIRE.search(self.titre))


def _texte(s: str) -> str:
    return re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


def _montant(s: str) -> Decimal | None:
    s = re.sub(r"[^\d]", "", s)
    return Decimal(s) if s else None


UTILITAIRE = re.compile(r"\b(van|fourgon|fourgonnette|cabine|benne|plateau|chassis|ch cab|utilitaire|l\dh\d)\b", re.I)
CARTE = re.compile(r'<article class="element".*?</article>', re.S)


def analyser_liste(page: str) -> list[Lot]:
    lots = []
    for bloc in CARTE.findall(page):
        lien = re.search(r'href="(/vehicule/([A-Z0-9]+)/[^"]*)"', bloc)
        marque = re.search(r'<h2 class="none marque02"><strong>(.*?)</strong>', bloc, re.S)
        titre = re.search(r"<h3>(.*?)</h3>", bloc, re.S)
        infos = re.search(r"<span>(\d{4})</span>\s*(?:-\s*<span>([\d\s]+)\s*Km</span>)?", bloc)
        prix = re.search(r'<div\s+class="elmt-prix[^"]*">(.*?)</div>', bloc, re.S)
        if not (lien and marque and titre and infos and prix):
            continue
        p = _texte(prix.group(1))
        montants = [_montant(m) for m in re.findall(r"\d[\d\s]*\s*€", p)]
        montants = [m for m in montants if m]
        if not montants:
            continue
        statut = "adjuge" if "djug" in p else "estimation" if "Estimation" in p else "mise_a_prix"
        photo = re.search(r'<img\s+(?:data-)?src="(https://[^"]+)"', bloc)
        dept = re.search(r"DEPT\s*:\s*(\w+)", bloc)
        lots.append(Lot(id=lien.group(2), url=BASE + lien.group(1), marque=_texte(marque.group(1)),
                        titre=_texte(titre.group(1)), annee=int(infos.group(1)),
                        km=int(re.sub(r"\D", "", infos.group(2) or "0") or 0), departement=dept.group(1) if dept else "",
                        statut=statut, prix_bas=min(montants), prix_haut=max(montants),
                        photo=photo.group(1) if photo else None))
    return lots


def _champ(t: str, nom: str) -> str | None:
    m = re.search(re.escape(nom) + r"\s*:\s*(.+?)(?=\s+[A-ZÉ][\w'’()éèêàç ]{1,40}\s:\s|\s+Observation\(s\)|\s+Equipements/Options|$)", t)
    return m.group(1).strip() if m else None


def completer(lot: Lot, page: str) -> Lot:
    t = _texte(re.sub(r"<script.*?</script>|<style.*?</style>", "", page, flags=re.S))
    immat = re.search(r"Mise en circulation\s*:\s*(\d\d)/(\d\d)/(\d{4})", t)
    vente = re.search(r"\bLe (\d\d)/(\d\d)/(\d\d)\s+Exposition", t)
    tva = re.search(r"TVA récupérable\s*:\s*(Oui|Non)", t)
    ch = _champ(t, "Puissance (ch)")
    obs = re.search(r"Observation\(s\)\s*(.*?)\s*Equipements/Options", t)
    cote = re.search(r"Cote 2\s*:\s*([\d\s]+)\s*€", t)
    dossier = re.search(r"(\d[\d\s]*)\s*€ de frais de dossier|frais de dossier[^.]{0,60}?s'élèvent à (\d[\d\s]*)\s*€", t)
    return replace(
        lot,
        immat=date(int(immat.group(3)), int(immat.group(2)), int(immat.group(1))) if immat else None,
        energie=_champ(t, "Energie"), boite=_champ(t, "Type de boite"),
        puissance_ch=int(ch) if ch and ch.isdigit() else None, carrosserie=_champ(t, "Carrosserie"),
        genre=_champ(t, "Genre"), tva_recuperable=(tva.group(1) == "Oui") if tva else None,
        observations=(obs.group(1) if obs else "")[:300],
        cote_salle=_montant(cote.group(1)) if cote else None,
        frais_dossier=_montant(next(g for g in dossier.groups() if g)) if dossier else lot.frais_dossier,
        date_vente=date(2000 + int(vente.group(3)), int(vente.group(2)), int(vente.group(1))) if vente else None,
    )


def lister(pages_max: int = 40, pause_s: float = 2.0) -> Iterator[Lot]:
    """Tous les lots de la liste publique, page après page."""
    vus = set()
    for n in range(1, pages_max + 1):
        lots = analyser_liste(telecharger(f"{BASE}/vehicule/liste?page={n}"))
        nouveaux = [l for l in lots if l.id not in vus]
        if not nouveaux:
            return
        for l in nouveaux:
            vus.add(l.id)
            yield l
        time.sleep(pause_s)


def detailler(lot: Lot, pause_s: float = 2.0) -> Lot:
    time.sleep(pause_s)
    return completer(lot, telecharger(lot.url))
