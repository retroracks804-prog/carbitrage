from datetime import date
from decimal import Decimal as D
from pathlib import Path

import pytest

from carbitrage.collecte import Annonce, autoscout24
from carbitrage.marge.parametres import charger
from carbitrage.recherche import CriteresRecherche, lancer
from carbitrage.recherche.moteur import slug

P = charger(Path(__file__).parent.parent / "parametres" / "baremes" / "2026-01-01.json")


def annonce(**kw) -> Annonce:
    base = dict(source="autoscout24", id_source="1", url="https://exemple.test/1", pays="BE",
                marque="Renault", modele="Clio", prix=D("9000"), devise="EUR",
                kilometrage=50000, date_premiere_immat=date(2021, 5, 1), vendeur_pro=True,
                version="Clio 1.0 TCe Zen", energie="Essence", boite="Manuelle",
                puissance_kw=67, co2_g_km=118, tva_deductible=True, id_marque=60, id_modele=1752,
                photo="https://exemple.test/p.jpg/480x360.webp")
    base.update(kw)
    return Annonce(**base)


def test_slug_comme_autoscout24():
    assert slug("Range Rover Évoque") == "range-rover-evoque"
    assert slug("Mercedes-Benz") == "mercedes-benz"


def test_criteres_valides_et_nettoyes():
    c = CriteresRecherche.depuis_dict({"marque": "Renault", "modele": "Clio", "pays": ["BE", "XX"],
                                       "annee_min": "2 020", "km_max": "", "categorie": "fusee", "pages": 99})
    assert (c.marque, c.modele, c.pays, c.annee_min, c.km_max, c.categorie, c.pages) == \
        ("renault", "clio", ["BE"], 2020, None, "voiture", 5)
    with pytest.raises(ValueError):
        CriteresRecherche.depuis_dict({"marque": " "})


def test_photo_agrandie():
    assert autoscout24._photo({"images": ["https://x/a.jpg/250x188.webp"]}) == "https://x/a.jpg/480x360.webp"
    assert autoscout24._photo({"images": []}) is None


def test_recherche_chiffre_tout_et_garde_les_photos():
    appels = []

    def collecter(pays, crit, pages):
        appels.append((pays, crit.id_modele))
        if pays == "FR":
            return [annonce(id_source=f"fr{i}", pays="FR", prix=D(p)) for i, p in enumerate((13000, 13500, 14000, 14500))]
        return [annonce(id_source=pays + "1"), annonce(id_source=pays + "2", id_modele=None)]

    r = lancer(CriteresRecherche("renault", "clio", pays=["BE", "DE"]), P, date(2026, 12, 17), collecter)
    assert r["collectees"] == 4 and r["chiffrees"] == 2
    assert ("FR", 1752) in appels
    chiffrees = [x for x in r["resultats"] if x["marge_ht"] is not None]
    assert chiffrees[0]["photo"].endswith("480x360.webp")
    assert all(x["raison"] == "modèle non comparé" for x in r["resultats"] if x["marge_ht"] is None)
