from datetime import date
from decimal import Decimal as D

from carbitrage.collecte import vpauto
from carbitrage.enchere.catalogue_vpauto import trouver

CARTE = """<ul><li><article class="element" data-vehicle-etincelle-id="MV1">
<a href="/vehicule/VS001MV1/abarth-595" title="x"><div class="elmt-content"><div class="elmt-photo">
<img src="https://fs.vpauto.net/pub/abc" alt="595"></div></div>
<span class="elmt-ville lot-importe">DEPT : 33</span>
<div class="elmt-infos grid-container"><div class="elmt-modele"><h2 class="none marque02"><strong>ABARTH</strong></h2>
<h3>595 1.4 Turbo 16V T-Jet 180 ch BVA5 Competizione</h3><div><span>2018</span> - <span>15600 Km</span></div></div>
<div class="elmt-prix "><span>Estimation</span><span class="prix">15600&euro; - 16400&euro;</span>
<span class="fees-notice">(Frais de vente inclus)</span></div></div></a></article></li></ul>"""

FICHE = """<div>Multi-sites Le 23/12/26 Exposition le lundi</div><div class="elmt-encherir">Estimation 15600€ - 16400€
TVA récupérable : Non</div><div>Informations générales Genre : VP Couleur : Gris TVA : Non Carrosserie : CI
Mise en circulation : 10/07/2018 Kilométrage : 15600 Energie : Essence CV (fiscaux) : 10 Puissance (ch) : 180
Type de boite : Automatique Observation(s) Suivi d'entretien Equipements/Options Climatisation</div>
<div>TVA récupérable : Non Cote 2 : 19000 € Prix neuf 3 : 22625 €</div>
<p>(1) Les frais de vente aux enchères sont intégrés dans le prix affiché. Restent à payer en sus, 200 € de frais de dossier</p>"""


def test_liste_et_fiche():
    [lot] = vpauto.analyser_liste(CARTE)
    assert (lot.marque, lot.annee, lot.km, lot.statut) == ("ABARTH", 2018, 15600, "estimation")
    assert (lot.prix_bas, lot.prix_haut, lot.departement) == (D(15600), D(16400), "33")
    lot = vpauto.completer(lot, FICHE)
    assert lot.immat == date(2018, 7, 10) and lot.date_vente == date(2026, 12, 23)
    assert (lot.energie, lot.boite, lot.puissance_ch, lot.tva_recuperable) == ("Essence", "Automatique", 180, False)
    assert lot.observations == "Suivi d'entretien"
    assert lot.cote_salle == D(19000) and lot.frais_dossier == D(200) and not lot.utilitaire


def test_plafond_identique_dans_les_deux_regimes():
    from carbitrage.enchere.vpauto_lots import plafond
    [lot] = vpauto.analyser_liste(CARTE)
    # 20 000 − 1,2 × (250 + 2 000) − 200 = 17 100
    assert plafond(D(20000), lot) == D(17100)


def test_modeles_reconnus():
    assert trouver("ABARTH", "595 1.4 Turbo")[3] == "595"
    assert trouver("BMW", "SERIE 3 TOURING 320d Xdrive 190 Ch")[3] == "320"
    assert trouver("BMW", "535d TOURING 313ch")[3] == "535"
    assert trouver("PEUGEOT", "3008 1.5 BlueHDi 130")[3] == "3008"
    assert trouver("MERCEDES-BENZ", "Classe A 180 d Progressive")[3] == "A 180"
    assert trouver("AIXAM", "D-TRUCK DIESEL FOURGON") is None
