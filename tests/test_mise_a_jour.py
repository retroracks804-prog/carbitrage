import json
from datetime import date
from decimal import Decimal as D
from pathlib import Path

import pytest

from carbitrage.marge.parametres import bareme_en_vigueur, charger_pour_date
from carbitrage.mise_a_jour import taux_change, transport, veille

RACINE = Path(__file__).resolve().parents[1]
BAREME = json.loads((RACINE / "parametres/baremes/2026-01-01.json").read_text(encoding="utf-8"))

FLUX_BCE = """<?xml version="1.0" encoding="UTF-8"?>
<gesmes:Envelope xmlns:gesmes="http://www.gesmes.org/xml/2002-08-01" xmlns="http://www.ecb.int/vocabulary/2002-08-01/eurofxref">
  <Cube><Cube time="2026-12-16">
    <Cube currency="CHF" rate="0.9300"/>
    <Cube currency="GBP" rate="0.8500"/>
  </Cube></Cube>
</gesmes:Envelope>"""


@pytest.fixture
def dossier(tmp_path):
    (tmp_path / "baremes").mkdir()
    for jour, tva in (("2026-01-01", "0.20"), ("2027-01-01", "0.21")):
        (tmp_path / "baremes" / f"{jour}.json").write_text(
            json.dumps({**BAREME, "taux_tva_france": tva}), encoding="utf-8"
        )
    return tmp_path


def test_bareme_choisi_selon_la_date_d_achat(dossier):
    assert bareme_en_vigueur(dossier, date(2026, 12, 31)).stem == "2026-01-01"
    assert bareme_en_vigueur(dossier, date(2027, 1, 1)).stem == "2027-01-01"
    assert charger_pour_date(dossier, date(2027, 3, 1)).taux_tva_france == D("0.21")


def test_pas_de_bareme_avant_le_premier(dossier):
    with pytest.raises(ValueError, match="Aucun barème"):
        bareme_en_vigueur(dossier, date(2025, 6, 1))


def test_taux_bce_inverses_et_appliques(dossier):
    jour = taux_change.mettre_a_jour(dossier, lire=lambda url: FLUX_BCE)
    assert jour == date(2026, 12, 16)
    p = charger_pour_date(dossier, date(2026, 12, 17))
    assert p.taux_change["CHF"] == D("1.075269")  # 1 / 0,93
    assert p.taux_change["NOK"] == D(BAREME["taux_change"]["NOK"])  # valeur du barème conservée


def test_flux_bce_vide_refuse():
    with pytest.raises(ValueError):
        taux_change.analyser_bce("<Envelope><Cube/></Envelope>")


def test_forfait_transport_suit_les_saisies(dossier):
    aujourd_hui = date(2026, 12, 17)
    obs = [transport.Observation("DE", D(m), date(2026, 12, 1)) for m in ("700", "720", "750", "760", "900")]
    obs += [transport.Observation("IT", D("1000"), date(2026, 12, 1))] * 2  # trop peu : ignoré
    obs += [transport.Observation("DE", D("5000"), date(2026, 1, 1))]  # trop ancien : ignoré
    assert transport.mettre_a_jour(dossier, obs, aujourd_hui) == {"DE": D("750")}
    p = charger_pour_date(dossier, aujourd_hui)
    assert p.transport_par_pays["DE"] == D("750")
    assert p.transport_par_pays["IT"] == D(BAREME["transport_par_pays"]["IT"])


def test_veille_alerte_quand_la_page_change(dossier):
    (dossier / "sources_veille.json").write_text(json.dumps({"sources": [
        {"nom": "malus-co2", "url": "https://exemple.test/malus", "concerne": "Malus"},
        {"nom": "vide", "url": "", "concerne": "Ignorée"},
    ]}), encoding="utf-8")
    page = {"html": "<p>Malus à partir de 108 g</p><script>jeton=1</script>"}
    lire = lambda url: page["html"]

    assert veille.verifier(dossier, date(2026, 12, 1), lire) == []  # premier passage
    page["html"] = "<p>Malus à partir de 108 g</p><script>jeton=2</script>"
    assert veille.verifier(dossier, date(2026, 12, 2), lire) == []  # scripts ignorés
    page["html"] = "<p>Malus à partir de 103 g</p>"
    changees = veille.verifier(dossier, date(2027, 1, 1), lire)

    assert [s.nom for s in changees] == ["malus-co2"]
    alerte = json.loads((dossier / "a_valider" / "2027-01-01-malus-co2.json").read_text(encoding="utf-8"))
    assert "vérifier le barème" in alerte["message"]


def test_veille_page_injoignable(dossier):
    (dossier / "sources_veille.json").write_text(json.dumps({"sources": [
        {"nom": "carte-grise", "url": "https://exemple.test/cg", "concerne": "Carte grise"}]}), encoding="utf-8")

    def panne(url):
        raise OSError("hors ligne")

    assert veille.verifier(dossier, date(2026, 12, 17), panne) == []
    assert (dossier / "a_valider" / "2026-12-17-carte-grise.json").exists()
