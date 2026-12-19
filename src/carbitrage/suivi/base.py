from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path

from ..collecte.annonce import Annonce

CONTROLES_JOURS = (4, 10, 21, 45, 90)  # contrôles après la première vue ; au-delà de 90 j : abandonnée
AGENT = "Mozilla/5.0 (compatible; Carbitrage/0.1)"


class _SansRedirection(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):  # une annonce retirée redirige vers la recherche
        return None


_ouvrir = urllib.request.build_opener(_SansRedirection()).open


def verifier(url: str) -> tuple[str, int | None, str | None]:
    """(« en_ligne », prix, date de publication) ou (« retiree », None, None) ou (« erreur », None, None)."""
    try:
        with _ouvrir(urllib.request.Request(url, headers={"User-Agent": AGENT}), timeout=30) as rep:
            html = rep.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        return ("retiree", None, None) if e.code in (301, 302, 303, 307, 308, 404, 410) else ("erreur", None, None)
    except (urllib.error.URLError, TimeoutError):
        return "erreur", None, None
    prix = re.search(r'"public":\{"price":"[^"]*","priceRaw":(\d+)', html)
    publie = re.search(r'"createdTimestampWithOffset":"(\d{4}-\d{2}-\d{2})', html)
    return "en_ligne", int(prix.group(1)) if prix else None, publie.group(1) if publie else None


def vers_dict(a: Annonce, jour: date) -> dict:
    return {
        "id": a.id_source, "url": a.url, "categorie": a.categorie, "marque": a.marque, "modele": a.modele,
        "id_marque": a.id_marque, "id_modele": a.id_modele, "version": a.version,
        "immat": a.date_premiere_immat.isoformat(), "km": a.kilometrage, "kw": a.puissance_kw,
        "energie": a.energie, "boite": a.boite, "pro": a.vendeur_pro,
        "prix_initial": int(a.prix), "prix": int(a.prix), "premier_vu": jour.isoformat(),
        "dernier_vu": jour.isoformat(), "publie": None, "controles": 0,
    }


def vers_annonce(d: dict) -> Annonce:
    """Une annonce suivie, sous la forme qu'utilise la cote (prix = dernier prix connu)."""
    from decimal import Decimal
    return Annonce(source="autoscout24", id_source=d["id"], url=d["url"], pays="FR", marque=d["marque"],
                   modele=d["modele"], prix=Decimal(d["prix"]), devise="EUR", kilometrage=d["km"],
                   date_premiere_immat=date.fromisoformat(d["immat"]), vendeur_pro=d["pro"],
                   version=d.get("version") or "", energie=d.get("energie"), boite=d.get("boite"),
                   puissance_kw=d.get("kw"), categorie=d.get("categorie", "voiture"),
                   id_marque=d.get("id_marque"), id_modele=d.get("id_modele"))


@dataclass
class Suivi:
    dossier: Path
    actives: dict[str, dict] = field(default_factory=dict)
    retirees: list[dict] = field(default_factory=list)

    @classmethod
    def charger(cls, dossier: Path) -> "Suivi":
        s = cls(Path(dossier))
        if (s.dossier / "actives.json").exists():
            s.actives = json.loads((s.dossier / "actives.json").read_text(encoding="utf-8"))
        if (s.dossier / "retirees.json").exists():
            s.retirees = json.loads((s.dossier / "retirees.json").read_text(encoding="utf-8"))
        return s

    def enregistrer(self) -> None:
        self.dossier.mkdir(parents=True, exist_ok=True)
        (self.dossier / "actives.json").write_text(json.dumps(self.actives, ensure_ascii=False) + "\n", encoding="utf-8")
        (self.dossier / "retirees.json").write_text(json.dumps(self.retirees, ensure_ascii=False) + "\n", encoding="utf-8")

    def ajouter(self, annonces: list[Annonce], jour: date) -> int:
        connues = {r["id"] for r in self.retirees}
        n = 0
        for a in annonces:
            if a.id_source not in self.actives and a.id_source not in connues:
                self.actives[a.id_source] = vers_dict(a, jour)
                n += 1
        return n

    def a_controler(self, jour: date) -> list[dict]:
        dues = []
        for d in self.actives.values():
            n = d["controles"]
            if n < len(CONTROLES_JOURS) and jour >= date.fromisoformat(d["premier_vu"]) + timedelta(days=CONTROLES_JOURS[n]):
                dues.append(d)
        return dues

    def noter(self, d: dict, etat: str, prix: int | None, publie: str | None, jour: date) -> None:
        if etat == "erreur":
            return  # on réessaiera au prochain passage
        if etat == "en_ligne":
            d["controles"] += 1
            d["dernier_vu"] = jour.isoformat()
            d["publie"] = d["publie"] or publie
            if prix:
                d["prix"] = prix
            if d["controles"] >= len(CONTROLES_JOURS):  # 90 jours sans se vendre : invendue, on arrête
                del self.actives[d["id"]]
                self.retirees.append({**d, "issue": "invendue", "retiree_le": None, "jours_en_ligne": None})
            return
        debut = date.fromisoformat(d["publie"] or d["premier_vu"])
        del self.actives[d["id"]]
        self.retirees.append({**d, "issue": "retiree", "retiree_le": jour.isoformat(),
                              "jours_en_ligne": (jour - debut).days})
