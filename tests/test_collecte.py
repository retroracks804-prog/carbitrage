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


# Page reconstituée d'après la structure attendue d'AutoScout24 (non vérifiée sur le vrai site).
PAGE = '<html><script id="__NEXT_DATA__" type="application/json">' + json.dumps({"props": {"pageProps": {"listings": [
    {"id": "a1", "url": "/angebote/vw-golf-a1",
     "vehicle": {"make": "Volkswagen", "model": "Golf", "modelVersionInput": "1.5 TSI Life", "fuel": "Benzin",
                 "transmission": "Schaltgetriebe", "mileageInKm": "60.000 km"},
     "price": {"priceFormatted": "€ 18.900,-", "vatLabel": "MwSt. ausweisbar"},
     "location": {"countryCode": "DE"}, "seller": {"type": "Dealer"},
     "tracking": {"firstRegistration": "05-2021", "mileage": "60000", "price": "18900"},
     "vehicleDetails": [{"data": "110 kW (150 PS)"}, {"data": "130 g/km (komb.)"}]},
    {"id": "a2", "url": "https://www.autoscout24.de/angebote/vw-golf-a2",
     "vehicle": {"make": "Volkswagen", "model": "Golf", "fuel": "Elektro"},
     "seller": {"type": "Private"},
     "tracking": {"firstRegistration": "03-2022", "mileage": "41000", "price": "21500"},
     "vehicleDetails": [{"data": "100 kW (136 PS)"}]},
    {"id": "incomplete", "vehicle": {"make": "Volkswagen"}},
]}}}) + "</script></html>"


def test_lecture_page_autoscout24():
    annonces = autoscout24.analyser_page(PAGE, "DE")
    assert len(annonces) == 2  # l'annonce incomplète est ignorée
    a, b = annonces
    assert (a.prix, a.kilometrage, a.date_premiere_immat) == (D("18900"), 60000, date(2021, 5, 1))
    assert a.vendeur_pro and a.tva_deductible and a.puissance_kw == 110 and a.co2_g_km == 130
    assert a.url == "https://www.autoscout24.de/angebote/vw-golf-a1"
    assert not b.vendeur_pro and b.electrique and b.tva_deductible is None


def test_page_sans_donnees_signalee():
    with pytest.raises(ValueError, match="structure du site"):
        autoscout24.analyser_page("<html></html>", "DE")


def test_url_de_recherche():
    url = autoscout24.url_recherche("BE", autoscout24.Criteres("volkswagen", "golf", prix_max=30000), page=2)
    assert url.startswith("https://www.autoscout24.be/lst/volkswagen/golf?")
    assert "cy=B" in url and "priceto=30000" in url and "page=2" in url


def test_recherche_s_arrete_quand_plus_de_resultats():
    pages = {1: PAGE, 2: '<script id="__NEXT_DATA__">{"props":{"pageProps":{"listings":[]}}}</script>'}
    lire = lambda url: pages[int(url.rsplit("page=", 1)[1].split("&")[0])]
    trouvees = list(autoscout24.rechercher("DE", autoscout24.Criteres("volkswagen"), pages=5, pause_s=0, lire=lire))
    assert len(trouvees) == 2


def test_estimation_revente_sur_comparables():
    est = estimer_revente(annonce(), references_fr())
    assert est.prix_ttc == D("25500") and est.nb_comparables == 4
    assert est.bas <= est.prix_ttc <= est.haut


def test_energies_de_langues_differentes_comparables():
    est = estimer_revente(annonce(energie="Benzin"), references_fr())  # références en « Essence »
    assert est is not None and est.nb_comparables == 4
    assert estimer_revente(annonce(energie="Diesel"), references_fr()) is None
    assert estimer_revente(annonce(energie="Hybrid (Elektro/Benzin)"), references_fr()) is None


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
