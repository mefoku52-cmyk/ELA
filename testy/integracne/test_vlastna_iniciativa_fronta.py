from types import SimpleNamespace

from behove_prostredie.autonomny_beh import AutonomnyBeh, TrvalaFrontaUloh
from behove_prostredie.orchestrator import SystemELA


def test_metakognitivny_signal_zaradi_idempotentnu_ulohu_a_worker_ju_spracuje(tmp_path):
    system = SystemELA(koren=tmp_path, testovaci_rezim=True)
    system.metakognicia.vyhodnot(
        SimpleNamespace(
            neistota=0.95,
            kandidati=[],
            poznamky=[],
            reprezentacia=SimpleNamespace(normalizovany_obsah="nejasny vstup"),
            kontext={},
        )
    )

    prvy_navrh = system._zhodnot_iniciativu()
    druhy_navrh = system._zhodnot_iniciativu()
    assert prvy_navrh is not None
    assert druhy_navrh is not None
    assert prvy_navrh["uloha_id"] == druhy_navrh["uloha_id"]

    vysledok = system.spracuj_pozadavku("Skontroluj dostupné informácie")
    iniciativa = vysledok.metadata["vlastna_iniciativa"]
    assert iniciativa["uloha_id"] == prvy_navrh["uloha_id"]
    assert iniciativa["stav"] == "caka"
    assert iniciativa["fronta_zapisany"] is True

    fronta = TrvalaFrontaUloh(system.autonomna_fronta_cesta)
    duplicitny_zapis = fronta.pridaj(
        prvy_navrh["obsah"],
        uloha_id=prvy_navrh["uloha_id"],
        metadata={"typ": "iniciativa"},
    )
    assert duplicitny_zapis.stav == "caka"
    assert fronta.stav()["celkom"] == 1

    worker_system = SystemELA(koren=tmp_path, testovaci_rezim=True)
    worker = AutonomnyBeh(
        worker_system,
        fronta_cesta=system.autonomna_fronta_cesta,
        worker_id="iniciativa-worker-test",
    )
    stav_workera = worker.spust(max_iteracii=1)

    assert stav_workera.posledna_uloha_id == prvy_navrh["uloha_id"]
    assert fronta.stav()["dokoncene"] == 1
    assert fronta.stav()["celkom"] == 1


def test_metakognitivny_rozpor_vytvori_iniciativu_aj_pri_nizsej_neistote(tmp_path):
    system = SystemELA(koren=tmp_path, testovaci_rezim=True)
    system.metakognicia.vyhodnot(
        SimpleNamespace(
            neistota=0.3,
            kandidati=[SimpleNamespace(skore=0.70), SimpleNamespace(skore=0.65)],
            poznamky=[],
            reprezentacia=SimpleNamespace(normalizovany_obsah="dve podobne interpretacie"),
            kontext={},
        )
    )

    signal = system.metakognicia.historia[-1]
    iniciativa = system._zhodnot_iniciativu()

    assert signal["rozpory"]
    assert signal["neistota"] < 0.7
    assert iniciativa is not None
    assert "rozpory" in iniciativa["obsah"]


def test_zlyhanie_zapisu_fronty_sa_neoznaci_ako_zaradene(tmp_path, monkeypatch):
    system = SystemELA(koren=tmp_path, testovaci_rezim=True)
    system.metakognicia.vyhodnot(
        SimpleNamespace(
            neistota=0.95,
            kandidati=[],
            poznamky=[],
            reprezentacia=SimpleNamespace(normalizovany_obsah="nejasny vstup"),
            kontext={},
        )
    )

    def zlyhaj(*args, **kwargs):
        raise OSError("disk offline")

    monkeypatch.setattr(TrvalaFrontaUloh, "pridaj", zlyhaj)
    vysledok = system.spracuj_pozadavku("Pokračuj bezpečne")
    iniciativa = vysledok.metadata["vlastna_iniciativa"]

    assert vysledok.uspesna is True
    assert iniciativa["stav"] == "chyba_fronty"
    assert iniciativa["fronta_zapisany"] is False
    assert "OSError" in iniciativa["chyba_fronty"]
