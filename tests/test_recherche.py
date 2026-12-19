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


def test_origine_des_marques():
    from carbitrage.catalogue import origine_de
    assert origine_de("Citroën") == "francaise" and origine_de("Jeep") == "americaine"
    assert origine_de("Mercedes-Benz") == "allemande" and origine_de("Marque inconnue") is None


def test_slug_comme_autoscout24():
    assert slug("Range Rover Évoque") == "range-rover-evoque"
    assert slug("Mercedes-Benz") == "mercedes-benz"


def test_criteres_valides_et_nettoyes():
    c = CriteresRecherche.depuis_dict({"marques": ["60"], "modele": "1961", "pays": ["BE", "XX"],
                                       "annee_min": "2 020", "km_max": "", "categorie": "fusee"})
    assert (c.marques, c.modele, c.pays, c.annee_min, c.km_max, c.categorie, c.pages) == \
        ([60], 1961, ["BE"], 2020, None, "voiture", 2)
    f = CriteresRecherche.depuis_dict({"marques": [60], "carburant": "diesel", "boite": "automatique"})
    assert (f.carburant, f.boite) == ("diesel", "automatique")
    assert CriteresRecherche.depuis_dict({"marques": [74], "carrosserie": "suv"}).carrosserie == "suv"
    assert CriteresRecherche.depuis_dict({"marques": [74], "categorie": "moto", "carrosserie": "suv"}).carrosserie is None
    assert CriteresRecherche.depuis_dict({"marques": [60], "carburant": "kérosène"}).carburant is None
    origine = CriteresRecherche.depuis_dict({"marques": [29, 19, 38], "modele": 1961})
    assert origine.modele is None and origine.pages == 1  # un modèle n'a de sens que pour une seule marque
    with pytest.raises(ValueError):
        CriteresRecherche.depuis_dict({"marques": []})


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

    r = lancer(CriteresRecherche([60], 1752, pays=["BE", "DE"]), P, date(2026, 12, 17), collecter)
    assert r["collectees"] == 4 and r["chiffrees"] == 2
    assert ("FR", 1752) in appels
    chiffrees = [x for x in r["resultats"] if x["marge_ht"] is not None]
    assert chiffrees[0]["photo"].endswith("480x360.webp")
    assert all(x["raison"] == "modèle non comparé" for x in r["resultats"] if x["marge_ht"] is None)
