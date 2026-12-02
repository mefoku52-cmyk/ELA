"""Regresný test celého toku SystemELA na izolovanej kópii dát."""
import shutil
from pathlib import Path

import pytest

from behove_prostredie.most import MostSystemu
from behove_prostredie.orchestrator import SystemELA
from vstupny_bod import vytvor_api, vytvor_system

KORENOVY = Path(__file__).resolve().parents[2]
KROKY = [
    "prijem", "kognicia", "pozornost", "hypotezy", "metakognicia",
    "temporal_spatial", "planovanie", "bezpecnost", "virtualna_simulacia",
    "vykonanie", "vyhodnotenie", "dlhodoba_pamat",
]


@pytest.fixture
def koren(tmp_path):
    (tmp_path / "konfiguracia").mkdir()
    shutil.copy2(
        KORENOVY / "konfiguracia" / "vychodzie_hodnoty.toml",
        tmp_path / "konfiguracia" / "vychodzie_hodnoty.toml",
    )
    return tmp_path


def test_bezpecnostne_nastavenia(koren):
    b = SystemELA(koren, testovaci_rezim=True).konfiguracia.bezpecnost
    assert b.externe_modely is False
    assert b.hardverove_akcie is False
    assert b.vyzadovat_schvalenie_akcie is True


def test_pozitivny_tok_ma_vsetky_kroky(koren):
    v = SystemELA(koren, testovaci_rezim=True).spracuj_pozadavku("Ahoj, toto je test toku", "rel_a")
    assert [k.nazov_kroku for k in v.kroky] == KROKY
    assert v.stav == "dokoncena"
    assert v.uspesna is True
    assert v.vykonana_akcia is True


def test_zapis_je_zamietnuty_aj_so_schvalenim(koren):
    n = SystemELA(koren, testovaci_rezim=True).spracuj_pozadavku(
        "Zapis nieco", "rel_a", navrhni_zapis=True, schvalene=True)
    assert n.navrh_akcie is not None and n.navrh_akcie.typ_akcie == "zapis"
    assert n.stav == "zamietnuta"
    assert n.vykonana_akcia is False
    assert n.kod_chyby == "AKCIA_ZAMIETNUTA"


def test_kontinuita_medzi_instanciami(koren):
    SystemELA(koren, testovaci_rezim=True).spracuj_pozadavku("Ahoj, toto je test toku", "rel_a")
    v2 = SystemELA(koren, testovaci_rezim=True).spracuj_pozadavku("Ahoj, toto je test toku", "rel_b")
    kog = [k for k in v2.kroky if k.nazov_kroku == "kognicia"][0]
    assert kog.vystup.get("nacitane_skusenosti", 0) >= 1


def test_pamat_testovacieho_rezimu_je_v_danom_koreni(koren):
    SystemELA(koren, testovaci_rezim=True).spracuj_pozadavku("Ahoj, toto je test toku", "rel_a")
    assert (koren / "ulozisko" / "data" / "dlhodoba_pamat_test.json").is_file()


def test_api_validacia_a_most(koren):
    system = vytvor_system(koren, testovaci_rezim=True)
    api = vytvor_api(system)
    o = api.poziadavka("Ahoj z API", "rel_api")
    assert o.kod == 200 and o.uspesna
    assert o.data["stav"] == "dokoncena"
    assert api.poziadavka("   ", "rel_api").kod == 400
    assert api.poziadavka("x", "rel_api", typ_vstupu="video").kod == 400
    out = MostSystemu(system).ako_prenos()({
        "identifikator": "z1", "obsah": "Ahoj cez most",
        "identifikator_relacie": "rel_most", "typ_vstupu": "text",
    })
    assert out["uspesna"] is True
    assert out["identifikator_ziadosti"] == "z1"
