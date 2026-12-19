import json
from datetime import date
from decimal import Decimal as D
from pathlib import Path

import pytest

from carbitrage.collecte import Annonce, classer
from carbitrage.collecte import autoscout24
from carbitrage.collecte.classement import puissance_fiscale
from carbitrage.collecte.revente import estimer_revente
from carbitrage.marge.parametres import charger

RACINE = Path(__file__).resolve().parents[1]
P = charger(RACINE / "parametres/baremes/2026-01-01.json")
JOUR = date(2026, 12, 17)


def annonce(**kw) -> Annonce:
    base = dict(source="test", id_source="1", url="https://exemple.test/1", pays="DE",
                marque="Volkswagen", modele="Golf", prix=D("18000"), devise="EUR",
                kilometrage=60000, date_premiere_immat=date(2021, 5, 1), vendeur_pro=True,
                energie="Essence", puissance_kw=110, co2_g_km=130, tva_deductible=True)
    base.update(kw)
    return Annonce(**base)


def references_fr(prix=(24000, 25000, 26000, 27000)):
    return [annonce(id_source=f"fr{i}", pays="FR", prix=D(p), kilometrage=55000 + i * 3000)
            for i, p in enumerate(prix)]


# Page reconstituée sur la structure réelle d'AutoScout24 (relevée le 2026-12-17), sans données personnelles.
def _listing(id_, prix, vendeur, immat, km, kw, co2="- (g/km)", carburant="Benzin", tva=None, **vehicule):
    price = {"priceRaw": prix, "priceFormatted": f"€ {prix:,},-".replace(",", ".")}
    if tva:
        price["vatLabel"] = tva
    return {"id": id_, "url": f"/angebote/vw-golf-{id_}", "price": price,
            "vehicle": {"make": "Volkswagen", "model": "Golf", "fuel": carburant,
                        "mileageInKm": f"{km:,} km".replace(",", "."), **vehicule},
            "location": {"countryCode": "DE"}, "seller": {"type": vendeur},
            "tracking": {"firstRegistration": immat, "mileage": str(km), "price": str(prix)},
            "vehicleDetails": [{"data": f"{kw} kW", "iconName": "speedometer", "ariaLabel": "Leistung"},
                               {"data": co2, "iconName": "leaf", "name": "co2Emission"},
                               {"data": "6,2 l/100 km (komb.)", "iconName": "water_drop"}]}


PAGE = '<html><script id="__NEXT_DATA__" type="application/json">' + json.dumps({"props": {"pageProps": {"listings": [
    _listing("a1", 18900, "Dealer", "05-2021", 60000, 110, "130 g/km (komb.)", tva="inkl. MwSt.",
             modelVersionInput="1.5 TSI Life", transmission="Schaltgetriebe"),
    _listing("a2", 21500, "PrivateSeller", "03-2022", 41000, 100, carburant="Elektro"),
    _listing("a3", 16900, "Dealer", "07-2019", 77800, 85),  # pro sans mention TVA : régime de la marge
    _listing("epave", 1, "PrivateSeller", "06-2009", 211200, 90),  # annonce d'appel : ignorée
    {"id": "incomplete", "vehicle": {"make": "Volkswagen"}},
]}}}) + "</script></html>"


def test_lecture_page_autoscout24():
    annonces = autoscout24.analyser_page(PAGE, "DE")
    assert len(annonces) == 3  # l'annonce incomplète et celle à 1 € sont ignorées
    a, b, c = annonces
    assert (a.prix, a.kilometrage, a.date_premiere_immat) == (D("18900"), 60000, date(2021, 5, 1))
    assert a.vendeur_pro and a.tva_deductible and a.puissance_kw == 110 and a.co2_g_km == 130
    assert a.url == "https://www.autoscout24.de/angebote/vw-golf-a1"
    assert not b.vendeur_pro and b.electrique and b.tva_deductible is None and b.co2_g_km is None
    assert c.vendeur_pro and c.tva_deductible is False


def test_page_sans_donnees_signalee():
    with pytest.raises(ValueError, match="structure du site"):
        autoscout24.analyser_page("<html></html>", "DE")


def test_url_de_recherche():
    url = autoscout24.url_recherche("BE", autoscout24.Criteres("volkswagen", "golf", prix_max=30000), page=2)
    assert url.startswith("https://www.autoscout24.be/fr/lst/volkswagen/golf?")
    assert "cy=B" in url and "priceto=30000" in url and "page=2" in url


def test_recherche_s_arrete_quand_plus_de_resultats():
    pages = {1: PAGE, 2: '<script id="__NEXT_DATA__">{"props":{"pageProps":{"listings":[]}}}</script>'}
    lire = lambda url: pages[int(url.rsplit("page=", 1)[1].split("&")[0])]
    trouvees = list(autoscout24.rechercher("DE", autoscout24.Criteres("volkswagen"), pages=5, pause_s=0, lire=lire))
    assert len(trouvees) == 3


def test_estimation_revente_sur_comparables():
    est = estimer_revente(annonce(), references_fr())
    assert est.prix_ttc == D("25500") and est.nb_comparables == 4
    assert est.bas <= est.prix_ttc <= est.haut


def test_energies_de_langues_differentes_comparables():
    est = estimer_revente(annonce(energie="Benzin"), references_fr())  # références en « Essence »
    assert est is not None and est.nb_comparables == 4
    assert estimer_revente(annonce(energie="Diesel"), references_fr()) is None
    assert estimer_revente(annonce(energie="Hybrid (Elektro/Benzin)"), references_fr()) is None


def test_comparables_fins_avant_larges():
    refs = [annonce(id_source=f"fr{i}", pays="FR", prix=D(p), version="1.5 TSI Life DSG", boite="Automatique")
            for i, p in enumerate((24000, 24500, 25000))]
    refs += [annonce(id_source=f"gti{i}", pays="FR", prix=D("32000"), puissance_kw=180, version="GTI DSG",
                     boite="Automatique") for i in range(3)]
    cible = annonce(version="1.5 TSI Life", boite="Automatik")  # 110 kW, boîte auto en allemand
    est = estimer_revente(cible, refs)
    assert est.precision == "fine" and est.prix_ttc == D("24500")  # les GTI ne faussent pas la revente
    manuelle = annonce(version="1.5 TSI Life", boite="Schaltgetriebe")
    assert estimer_revente(manuelle, refs).precision == "large"


def test_boite_et_finition_reconnues():
    from carbitrage.collecte.revente import boite_commune, finition_haute
    assert boite_commune(annonce(boite=None, version="1.0 TSI DSG Life")) == "automatique"
    assert boite_commune(annonce(boite="Manuelle", version="")) == "manuelle"
    assert boite_commune(annonce(boite=None, version="Heated seats")) is None
    assert finition_haute(annonce(version="1.0 eTSI R-Line"))
    assert not finition_haute(annonce(version="1.0 TSI Life"))


def test_estimation_impossible_sans_comparables():
    assert estimer_revente(annonce(modele="Polo"), references_fr()) is None


def test_puissance_fiscale():
    assert puissance_fiscale(annonce(puissance_kw=110, co2_g_km=130)) == 8  # 130/45 + (110/40)^1,6
    assert puissance_fiscale(annonce(puissance_kw=None)) is None


def test_classement_par_marge():
    a_bas = annonce(id_source="cher", prix=D("23000"))
    a_haut = annonce(id_source="affaire", prix=D("17000"))
    sans_regime = annonce(id_source="tva?", tva_deductible=None)
    polo = annonce(id_source="polo", modele="Polo")
    affaires, ecartees = classer([a_bas, a_haut, sans_regime, polo], references_fr(), P, JOUR)
    assert [x.annonce.id_source for x in affaires] == ["affaire", "cher"]
    assert affaires[0].fiche.marge_nette_ht > affaires[1].fiche.marge_nette_ht
    assert {e.annonce.id_source for e in ecartees} == {"tva?", "polo"}


def test_criteres_reverifies_apres_le_site():
    from carbitrage.collecte.autoscout24 import Criteres, respecte
    c = Criteres(prix_max=30000, annee_min=2019, km_max=100000)
    assert respecte(annonce(), c)
    assert not respecte(annonce(date_premiere_immat=date(2018, 4, 1)), c)
    assert not respecte(annonce(prix=D("31000")), c)
    assert not respecte(annonce(kilometrage=120000), c)


def test_url_par_type_et_identifiants():
    from carbitrage.collecte.autoscout24 import Criteres, url_recherche
    u = url_recherche("FR", Criteres(categorie="utilitaire", id_marque=54, id_modele=16612, annee_min=2019))
    assert u.startswith("https://www.autoscout24.fr/lst-transporter?") and "mmmv=54%7C16612%7C%7C" in u
    assert "atype" not in u
    assert "/lst-moto?" in url_recherche("DE", Criteres(categorie="moto"))
    assert "atype=C" in url_recherche("DE", Criteres(marque="audi", modele="q5"))


def test_vehicules_accidentes_ecartes():
    c = autoscout24.Criteres()
    assert not autoscout24.respecte(annonce(version="Golf 1.5 TSI Motorschaden"), c)
    assert not autoscout24.respecte(annonce(version="Clio V incidentata"), c)
    assert not autoscout24.respecte(annonce(version="3008 1.5 BlueHDi probleme pompe!! Allure"), c)
    assert not autoscout24.respecte(annonce(version="Golf 2.0 TDI moteur HS"), c)
    assert autoscout24.respecte(annonce(version="Golf 1.5 TSI Life"), c)


def test_url_carburant_et_boite():
    u = autoscout24.url_recherche("DE", autoscout24.Criteres(id_marque=60, carburant="2,3", boite="A"))
    assert "fuel=2%2C3" in u and "gear=A" in u
    assert "body=4" in autoscout24.url_recherche("DE", autoscout24.Criteres(id_marque=74, carrosserie="4"))
