from datetime import date
from decimal import Decimal as D

import pytest

from carbitrage.marge import (
    Parametres,
    RegimeTVA,
    RegimeVendeur,
    TypeVendeur,
    Vehicule,
    calculer_marge,
)

ACHAT = date(2026, 12, 17)


@pytest.fixture
def p() -> Parametres:
    return Parametres(
        taux_tva_france=D("0.20"),
        taux_tva_pays={"DE": D("0.19"), "BE": D("0.21"), "FR": D("0.20"), "CH": D("0.081")},
        taux_change={"CHF": D("1.07")},
        transport_par_pays={"FR": D("300"), "DE": D("800"), "BE": D("500"), "CH": D("900")},
        documents_import_ht=D("300"),
        taux_douane_par_pays={},
        taux_douane_defaut=D("0.10"),
        carte_grise_tarif_cv={},
        carte_grise_tarif_cv_defaut=D("50"),
        carte_grise_frais_fixes=D("13.76"),
        regions_exonerant_electrique=frozenset({"IDF"}),
        malus_bareme={118: D("50"), 140: D("1000"), 160: D("5000")},
        malus_decote_par_an=D("0.10"),
        neuf_fiscal_mois=6,
        neuf_fiscal_km=6000,
    )


def vehicule(**kw) -> Vehicule:
    base = dict(
        prix_achat=D("23800"),
        pays_origine="DE",
        type_vendeur=TypeVendeur.PRO,
        regime_vendeur=RegimeVendeur.NORMAL,
        date_premiere_immat=date(2022, 3, 1),
        kilometrage=60000,
        puissance_fiscale=7,
        co2_g_km=130,
        prix_revente_ttc=D("30000"),
    )
    base.update(kw)
    return Vehicule(**base)


def test_pro_allemand_tva_recuperable(p):
    f = calculer_marge(vehicule(), p, ACHAT)
    assert f.regime is RegimeTVA.RECUPERABLE
    assert f.achat_ht == D("20000.00")  # 23 800 TTC à 19 %
    assert f.achat_ttc == D("20000.00")  # achat intracommunautaire payé HT
    assert f.carte_grise == D("363.76")  # 7 CV x 50 + 13,76
    assert f.malus == D("25.00")  # 50 € réduit de 50 % (5 périodes de 12 mois entamées)
    assert f.cout_revient_ht == D("21488.76")
    assert f.revente_ht == D("25000.00")
    assert f.tva_due_revente == D("5000.00")
    assert f.marge_nette_ht == D("3511.24")


def test_particulier_belge_tva_sur_marge(p):
    v = vehicule(
        prix_achat=D("15000"),
        pays_origine="BE",
        type_vendeur=TypeVendeur.PARTICULIER,
        regime_vendeur=None,
        date_premiere_immat=date(2019, 6, 10),
        kilometrage=90000,
        puissance_fiscale=5,
        co2_g_km=None,
        prix_revente_ttc=D("20000"),
    )
    f = calculer_marge(v, p, ACHAT)
    assert f.regime is RegimeTVA.MARGE
    assert f.achat_ht == f.achat_ttc == D("15000.00")
    assert f.tva_due_revente == D("833.33")  # (20 000 - 15 000) x 20/120
    assert f.cout_revient_ht == D("16063.76")
    assert f.marge_nette_ht == D("3102.91")
    assert any("CO2 inconnu" in a for a in f.alertes)


def test_pro_sous_regime_marge(p):
    f = calculer_marge(vehicule(regime_vendeur=RegimeVendeur.MARGE), p, ACHAT)
    assert f.regime is RegimeTVA.MARGE
    assert f.achat_ht == D("23800.00")  # rien à récupérer


@pytest.mark.parametrize(
    "immat, km, attendu",
    [
        (date(2026, 10, 1), 3000, RegimeTVA.NEUF_FISCAL),  # moins de 6 mois
        (date(2024, 1, 1), 5000, RegimeTVA.NEUF_FISCAL),  # au plus 6 000 km
        (date(2024, 1, 1), 6000, RegimeTVA.NEUF_FISCAL),
        (date(2026, 5, 1), 6001, RegimeTVA.MARGE),  # 7 mois et plus de 6 000 km
    ],
)
def test_neuf_au_sens_fiscal(p, immat, km, attendu):
    v = vehicule(type_vendeur=TypeVendeur.PARTICULIER, regime_vendeur=None,
                 date_premiere_immat=immat, kilometrage=km)
    assert calculer_marge(v, p, ACHAT).regime is attendu


def test_neuf_fiscal_tva_sur_le_prix_total(p):
    v = vehicule(type_vendeur=TypeVendeur.PARTICULIER, regime_vendeur=None,
                 prix_achat=D("20000"), kilometrage=3000)
    f = calculer_marge(v, p, ACHAT)
    assert f.achat_ht == D("20000.00")  # particulier : pas de TVA à retirer
    assert f.tva_due_revente == D("5000.00")


def test_import_suisse_avec_douane(p):
    v = vehicule(prix_achat=D("20000"), devise="CHF", pays_origine="CH",
                 type_vendeur=TypeVendeur.PARTICULIER, regime_vendeur=None)
    f = calculer_marge(v, p, ACHAT)
    assert f.regime is RegimeTVA.IMPORT
    assert f.achat_ht == D("21400.00")
    assert f.douane == D("2230.00")  # 10 % de (21 400 + 900)
    assert f.tva_due_revente == D("5000.00")


def test_achat_en_france_sans_frais_d_import(p):
    v = vehicule(prix_achat=D("24000"), pays_origine="FR")
    f = calculer_marge(v, p, ACHAT)
    assert f.achat_ht == D("20000.00")
    assert f.achat_ttc == D("24000.00")
    assert f.carte_grise == f.malus == f.documents_ht == D("0.00")
    assert f.transport_ht == D("300.00")


def test_transport_saisi_par_le_marchand(p):
    f = calculer_marge(vehicule(), p, ACHAT, transport_marchand=D("650"))
    assert f.transport_ht == D("650.00")


def test_malus_nul_apres_dix_ans(p):
    v = vehicule(date_premiere_immat=date(2016, 1, 1), co2_g_km=170)
    assert calculer_marge(v, p, ACHAT).malus == D("0.00")


def test_electrique_exonere(p):
    v = vehicule(electrique=True, co2_g_km=0, region_immatriculation="IDF")
    f = calculer_marge(v, p, ACHAT)
    assert f.malus == D("0.00")
    assert f.carte_grise == D("13.76")  # seuls les frais fixes


def test_pro_sans_regime_connu(p):
    with pytest.raises(ValueError, match="régime de TVA"):
        calculer_marge(vehicule(regime_vendeur=None), p, ACHAT)


def test_alerte_marge_negative(p):
    f = calculer_marge(vehicule(prix_revente_ttc=D("20000")), p, ACHAT)
    assert f.marge_nette_ht < 0
    assert any("négative" in a for a in f.alertes)


def test_taxes_refacturees_au_client():
    """Carte grise et malus refacturés : hors coût de revient, ajoutés au prix client."""
    from datetime import date as _d
    from decimal import Decimal as _D
    from carbitrage.marge import TypeVendeur as _T, Vehicule as _V, calculer_marge as _c
    from carbitrage.marge.parametres import charger as _ch
    from pathlib import Path as _P
    p = _ch(_P(__file__).parent.parent / "parametres" / "baremes" / "2026-01-01.json")
    v = _V(prix_achat=_D("30000"), pays_origine="DE", type_vendeur=_T.PARTICULIER,
           date_premiere_immat=_d(2024, 1, 10), kilometrage=30000, puissance_fiscale=12,
           prix_revente_ttc=_D("45000"), co2_g_km=170)
    garage = _c(v, p, _d(2026, 12, 17))
    client = _c(v, p, _d(2026, 12, 17), taxes_refacturees=True)
    taxes = garage.carte_grise + garage.malus
    assert garage.malus > 0
    assert client.cout_revient_ht == garage.cout_revient_ht - taxes
    assert client.marge_nette_ht == garage.marge_nette_ht + taxes
    assert client.prix_client_ttc == _D("45000") + taxes
    assert garage.prix_client_ttc is None
    assert any("Malus refacturé" in a for a in client.alertes)
