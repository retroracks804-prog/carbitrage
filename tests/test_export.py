import json
from datetime import date, datetime, timezone
from decimal import Decimal as D
from pathlib import Path

from carbitrage.collecte import Annonce, classer
from carbitrage.export import exporter
from carbitrage.marge.parametres import charger

P = charger(Path(__file__).parent.parent / "parametres" / "baremes" / "2026-01-01.json")
JOUR = date(2026, 12, 17)


def annonce(**kw) -> Annonce:
    base = dict(source="autoscout24", id_source="1", url="https://exemple.test/1", pays="DE",
                marque="Volkswagen", modele="Golf", prix=D("18000"), devise="EUR",
                kilometrage=60000, date_premiere_immat=date(2021, 5, 1), vendeur_pro=True,
                version="Golf 1.5 TSI Life", energie="Essence", boite="Automatique",
                puissance_kw=110, co2_g_km=130, tva_deductible=True)
    base.update(kw)
    return Annonce(**base)


def test_export_json_pour_le_site(tmp_path):
    refs = [annonce(id_source=f"fr{i}", pays="FR", prix=D(p)) for i, p in enumerate((24000, 25000, 26000))]
    affaires, _ = classer([annonce(id_source="a"), annonce(id_source="b", prix=D("16000"))],
                          refs, P, JOUR, taxes_refacturees=True)
    sortie = tmp_path / "data" / "affaires.json"
    exporter([("Golf", affaires, 2), ("Golf bis", affaires, 2)], sortie,
             maintenant=datetime(2026, 12, 17, 12, 0, tzinfo=timezone.utc))
    d = json.loads(sortie.read_text(encoding="utf-8"))
    assert d["mis_a_jour"] == "2026-12-17T12:00+00:00"
    assert [r["collectees"] for r in d["recherches"]] == [2, 2]
    assert len(d["affaires"]) == 2  # une annonce présente dans deux recherches n'est comptée qu'une fois
    premiere = d["affaires"][0]
    assert premiere["marge_ht"] >= d["affaires"][1]["marge_ht"]
    assert premiere["precision"] == "fine" and premiere["regime"] == "recuperable"
    assert premiere["prix_client_ttc"] == premiere["revente_ttc"] + premiere["carte_grise"] + premiere["malus"]
    assert not any(t.startswith("Barèmes provisoires") for t in premiere["alertes"])
    # aucune donnée personnelle de vendeur
    assert not {"vendeur", "telephone", "nom_vendeur", "adresse"} & set(premiere)


def test_raisons_a_verifier():
    refs = [annonce(id_source=f"fr{i}", pays="FR", prix=D(p)) for i, p in enumerate((24000, 25000, 26000))]
    affaires, _ = classer([annonce(id_source="a")], refs, P, JOUR, taxes_refacturees=True)
    from carbitrage.export import affaire_vers_dict
    d = affaire_vers_dict(affaires[0], "")
    assert d["a_verifier"] and any("3 annonces" in t for t in d["a_verifier_pourquoi"])
