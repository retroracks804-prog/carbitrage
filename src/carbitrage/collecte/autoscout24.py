"""Connecteur AutoScout24 (Allemagne, Belgique, Italie, Pays-Bas, Autriche, Espagne, Luxembourg, France).

Les pages de résultats d'AutoScout24 embarquent leurs annonces en JSON dans
une balise <script id="__NEXT_DATA__">. Le parseur lit ce JSON en tolérant
les variantes de noms de champs.

Structure vérifiée sur autoscout24.de le 2026-12-17 (props.pageProps.listings,
20 annonces par page). Les tests utilisent une page reconstituée sur ce modèle,
sans données personnelles.

TVA : chez un vendeur pro, le site affiche une mention de TVA dans
price.vatLabel (« inkl. MwSt. », « TVA incl. »...) quand la TVA est facturée
normalement. Son absence chez un pro est lue comme un véhicule vendu sous le
régime de la marge (§25a en Allemagne) : hypothèse à confirmer.
"""

from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any, Callable, Iterator
from urllib.parse import urlencode

from ..mise_a_jour.commun import telecharger
from .annonce import Annonce

DOMAINES = {
    "DE": "www.autoscout24.de", "BE": "www.autoscout24.be", "IT": "www.autoscout24.it",
    "NL": "www.autoscout24.nl", "AT": "www.autoscout24.at", "ES": "www.autoscout24.es",
    "LU": "www.autoscout24.lu", "FR": "www.autoscout24.fr",
}
PREFIXE_LANGUE = {"BE": "fr/", "LU": "fr/"}  # sites multilingues : la langue fait partie du chemin
CODE_PAYS = {"DE": "D", "BE": "B", "IT": "I", "NL": "NL", "AT": "A", "ES": "E", "LU": "L", "FR": "F"}

CHEMINS = {"voiture": "lst", "utilitaire": "lst-transporter", "moto": "lst-moto"}
PRIX_MINIMUM = 500  # en dessous : annonce d'appel ou épave, ignorée
ELECTRIQUE = re.compile(r"elektr|électr|electr", re.I)


@dataclass(frozen=True)
class Criteres:
    marque: str = ""  # slug AutoScout24, ex. "volkswagen"
    modele: str = ""  # ex. "golf"
    prix_max: int | None = None
    prix_min: int | None = None
    km_max: int | None = None
    annee_min: int | None = None
    categorie: str = "voiture"  # voiture, utilitaire ou moto
    id_marque: int | None = None  # à la place de marque/modele : identifiants AutoScout24
    id_modele: int | None = None
    carburant: str | None = None  # codes AutoScout24 : B essence, D diesel, E électrique, 2,3 hybrides, L,C gaz
    boite: str | None = None  # A automatique, M manuelle
    carrosserie: str | None = None  # codes AutoScout24, ex. "4" SUV, "5" break, "1" citadine
    plus_recentes: bool = False  # annonces publiées le plus récemment d'abord


def url_recherche(pays: str, c: Criteres, page: int = 1) -> str:
    chemin = "/".join(x for x in (CHEMINS[c.categorie], c.marque, c.modele) if x)
    params: dict[str, Any] = {"cy": CODE_PAYS[pays], "sort": "age" if c.plus_recentes else "standard",
                              "desc": "1" if c.plus_recentes else "0", "page": page,
                              "damaged_listing": "exclude"}
    if c.categorie == "voiture":
        params["atype"] = "C"
    if c.carburant:
        params["fuel"] = c.carburant
    if c.boite:
        params["gear"] = c.boite
    if c.carrosserie:
        params["body"] = c.carrosserie
    if c.id_marque:
        params["mmmv"] = f"{c.id_marque}|{c.id_modele or ''}||"
    if c.prix_min:
        params["pricefrom"] = c.prix_min
    if c.prix_max:
        params["priceto"] = c.prix_max
    if c.km_max:
        params["kmto"] = c.km_max
    if c.annee_min:
        params["fregfrom"] = c.annee_min
    return f"https://{DOMAINES[pays]}/{PREFIXE_LANGUE.get(pays, '')}{chemin}?{urlencode(params)}"


def _entier(x: Any) -> int | None:
    if isinstance(x, (int, float)):
        return int(x)
    if isinstance(x, str):
        chiffres = re.sub(r"[^\d]", "", x)
        return int(chiffres) if chiffres else None
    return None


def _premier(d: dict, *chemins: str) -> Any:
    """Première valeur trouvée parmi plusieurs chemins « a.b.c »."""
    for chemin in chemins:
        v: Any = d
        for cle in chemin.split("."):
            v = v.get(cle) if isinstance(v, dict) else None
        if v not in (None, ""):
            return v
    return None


def _date_immat(texte: Any) -> date | None:
    m = re.search(r"(\d{1,2})[/\-.](\d{4})", str(texte or ""))
    return date(int(m.group(2)), int(m.group(1)), 1) if m else None


def _detail(brut: dict, icone: str, nom: str) -> str:
    """Valeur d'une ligne de vehicleDetails, repérée par son icône ou son nom (indépendants de la langue)."""
    for d in brut.get("vehicleDetails") or []:
        if isinstance(d, dict) and (d.get("iconName") == icone or d.get("name") == nom):
            return str(d.get("data") or "")
    return ""


def _photo(brut: dict) -> str | None:
    images = brut.get("images")
    if isinstance(images, list) and images and isinstance(images[0], str):
        return re.sub(r"/\d+x\d+\.webp$", "/480x360.webp", images[0])
    return None


def _id_marque(brut: dict) -> int | None:
    m = re.search(r"make_id:(\d+)", str(_premier(brut, "tracking.modelTaxonomy") or ""))
    return int(m.group(1)) if m else None


def _annonce(brut: dict, pays: str, categorie: str = "voiture") -> Annonce | None:
    prix = _entier(_premier(brut, "price.priceRaw", "tracking.price", "price.priceFormatted"))
    km = _entier(_premier(brut, "tracking.mileage", "vehicle.mileageInKm", "vehicle.mileage"))
    immat = _date_immat(_premier(brut, "tracking.firstRegistration", "vehicle.firstRegistration"))
    marque = _premier(brut, "vehicle.make")
    modele = _premier(brut, "vehicle.model")
    if None in (prix, km, immat, marque, modele) or prix < PRIX_MINIMUM:
        return None  # annonce incomplète, d'appel ou épave : ignorée
    kw = re.search(r"(\d{2,4})\s*kW", _detail(brut, "speedometer", "power"))
    co2 = re.search(r"(\d{1,3})\s*g/km", _detail(brut, "leaf", "co2Emission"))
    energie = _premier(brut, "vehicle.fuel", "tracking.fuelType")
    vendeur = str(_premier(brut, "seller.type") or "").lower()
    pro = vendeur in ("dealer", "d", "professional", "pro")
    url = str(_premier(brut, "url") or "")
    return Annonce(
        source="autoscout24",
        id_source=str(_premier(brut, "id") or url),
        url=url if url.startswith("http") else f"https://{DOMAINES[pays]}{url}",
        pays=str(_premier(brut, "location.countryCode") or pays).upper(),
        marque=str(marque),
        modele=str(modele),
        version=str(_premier(brut, "vehicle.modelVersionInput", "vehicle.version") or ""),
        prix=Decimal(prix),
        devise="EUR",
        kilometrage=km,
        date_premiere_immat=immat,
        vendeur_pro=pro,
        energie=str(energie) if energie else None,
        boite=_premier(brut, "vehicle.transmission"),
        puissance_kw=int(kw.group(1)) if kw else None,
        co2_g_km=int(co2.group(1)) if co2 else None,
        tva_deductible=bool(_premier(brut, "price.vatLabel")) if pro else None,
        electrique=bool(energie and ELECTRIQUE.search(str(energie))),
        categorie=categorie,
        id_marque=_id_marque(brut),
        id_modele=_entier(_premier(brut, "vehicle.modelId")),
        photo=_photo(brut),
    )


def analyser_page(html: str, pays: str, categorie: str = "voiture") -> list[Annonce]:
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S)
    if not m:
        raise ValueError("Page AutoScout24 sans données __NEXT_DATA__ : structure du site changée ?")
    donnees = json.loads(m.group(1))
    listings = _premier(donnees, "props.pageProps.listings") or []
    return [a for a in (_annonce(b, pays, categorie) for b in listings) if a is not None]


# Mots qui signalent un véhicule accidenté, en panne ou vendu pour pièces (de, fr, nl, it, es, en).
ETAT_DOUTEUX = re.compile(
    r"unfall|defekt|motorschaden|getriebeschaden|hagel|bastler|ohne tüv|export|"
    r"accident|sinistr|endommag|pour pi[eè]ces|panne|moteur hs|"
    r"schade|motorprobleem|incidentat|guast|danneggiat|per ricambi|"
    r"averiad|siniestr|para piezas|damaged|spares|non roulant|"
    r"probl[eè]m|r[ée]parer|[àa] revoir|kaputt|reparaturbed|difett|da riparare|averia|faulty|"
    r"\bhs\b|moteur (?:hs|cass)|boite (?:hs|cass)",
    re.I,
)


def etat_douteux(a: Annonce) -> bool:
    return bool(ETAT_DOUTEUX.search(a.version or ""))


def respecte(a: Annonce, c: Criteres) -> bool:
    """L'annonce respecte-t-elle les critères de prix, de kilométrage et d'année,
    et n'annonce-t-elle pas un véhicule accidenté ou en panne ?"""
    if etat_douteux(a):
        return False
    if c.prix_max is not None and a.prix > c.prix_max:
        return False
    if c.prix_min is not None and a.prix < c.prix_min:
        return False
    if c.km_max is not None and a.kilometrage > c.km_max:
        return False
    if c.annee_min is not None and a.date_premiere_immat.year < c.annee_min:
        return False
    return True


def rechercher(
    pays: str,
    criteres: Criteres,
    pages: int = 3,
    pause_s: float = 3.0,
    lire: Callable[[str], str] = telecharger,
) -> Iterator[Annonce]:
    """Parcourt quelques pages de résultats, avec une pause entre chaque requête."""
    for page in range(1, pages + 1):
        annonces = analyser_page(lire(url_recherche(pays, criteres, page)), pays, criteres.categorie)
        if not annonces:
            return
        # Certains sites du réseau ignorent un filtre de l'adresse : on le revérifie ici.
        yield from (a for a in annonces if respecte(a, criteres))
        if page < pages:
            time.sleep(pause_s)
