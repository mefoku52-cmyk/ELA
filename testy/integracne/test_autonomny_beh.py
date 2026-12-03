import json
import tempfile
import threading
from pathlib import Path

from behove_prostredie.autonomny_beh import AutonomnyBeh, TrvalaFrontaUloh
from behove_prostredie.orchestrator import SystemELA


def test_autonomny_beh_bezi_a_zastavi_sa():
    with tempfile.TemporaryDirectory() as td:
        s = SystemELA(koren=Path(td), testovaci_rezim=True)
        beh = AutonomnyBeh(s)
        stav = beh.spust(vstupy=["pozoruj stav", "skontroluj pamat"], max_iteracii=3, identifikator_relacie="auto1")
        assert stav.iteracia == 3
        assert stav.bezi is False
        assert stav.posledny_vysledok is not None
        assert stav.posledny_vysledok.get("stav") in {"dokoncena", "zamietnuta"}


def test_autonomny_beh_stop_event():
    with tempfile.TemporaryDirectory() as td:
        s = SystemELA(koren=Path(td), testovaci_rezim=True)
        stop = threading.Event()
        beh = AutonomnyBeh(s, stop_event=stop)

        def gen(i, _):
            if i == 2:
                stop.set()
            return f"krok {i}"

        stav = beh.spust(generator_vstupu=gen, max_iteracii=10, interval_s=0.01)
        assert stav.iteracia >= 1
        assert stav.iteracia <= 2
        assert stav.bezi is False


def test_autonomny_beh_checkpoint_a_obnova():
    with tempfile.TemporaryDirectory() as td:
        koren = Path(td)
        checkpoint = koren / "autonomny" / "checkpoint.json"
        s = SystemELA(koren=koren, testovaci_rezim=True)
        stop = threading.Event()
        beh = AutonomnyBeh(s, stop_event=stop, checkpoint_cesta=checkpoint)

        def gen(i, _):
            if i == 2:
                stop.set()
            return f"krok {i}"

        stav = beh.spust(generator_vstupu=gen, max_iteracii=10, interval_s=0.01)
        assert checkpoint.exists()
        assert stav.iteracia >= 1

        s2 = SystemELA(koren=koren, testovaci_rezim=True)
        beh2 = AutonomnyBeh(s2, checkpoint_cesta=checkpoint)
        obnoveny = beh2.nacitaj_checkpoint()
        assert obnoveny is not None
        assert obnoveny.iteracia == stav.iteracia
        stav2 = beh2.spust(vstupy=["obnoveny krok"], max_iteracii=stav.iteracia + 2, obnov_z_checkpointu=True)
        assert stav2.iteracia >= stav.iteracia + 1
        assert stav2.obnovene_z_checkpointu is True


def test_autonomny_beh_obnovi_poskodeny_checkpoint_z_bak():
    with tempfile.TemporaryDirectory() as td:
        koren = Path(td)
        checkpoint = koren / "autonomny" / "checkpoint.json"
        checkpoint.parent.mkdir(parents=True, exist_ok=True)
        bak = checkpoint.with_suffix(".json.bak")
        payload = {"beh_id": "b1", "iteracia": 2, "bezi": False, "dokoncene_ulohy_ids": ["u1", "u2"]}
        bak.write_text(json.dumps(payload), encoding="utf-8")
        checkpoint.write_text("{poskodene", encoding="utf-8")

        beh = AutonomnyBeh(SystemELA(koren=koren, testovaci_rezim=True), checkpoint_cesta=checkpoint)
        stav = beh.nacitaj_checkpoint()
        assert stav is not None
        assert stav.iteracia == 2
        assert stav.checkpoint_chyba
        assert "obnovene_z_bak" in stav.checkpoint_chyba
        # main checkpoint bol opravený
        json.loads(checkpoint.read_text(encoding="utf-8"))


def test_nudzove_zastavenie_zastavi_autonomny_cyklus():
    with tempfile.TemporaryDirectory() as td:
        s = SystemELA(koren=Path(td), testovaci_rezim=True)
        beh = AutonomnyBeh(s)

        def gen(i, _):
            if i == 2:
                s.bezpecnost.aktivuj_nudzove_zastavenie("test")
            return f"krok {i}"

        stav = beh.spust(generator_vstupu=gen, max_iteracii=10, interval_s=0.01)
        assert stav.iteracia <= 2
        assert beh.stop_event.is_set() is True


def test_trvala_fronta_idempotencia_po_restarte():
    with tempfile.TemporaryDirectory() as td:
        koren = Path(td)
        fronta_cesta = koren / "autonomny" / "fronta.json"
        checkpoint = koren / "autonomny" / "checkpoint.json"
        fronta = TrvalaFrontaUloh(fronta_cesta)
        fronta.pridaj("uloha A", uloha_id="uA")
        fronta.pridaj("uloha B", uloha_id="uB")

        s1 = SystemELA(koren=koren, testovaci_rezim=True)
        beh1 = AutonomnyBeh(s1, checkpoint_cesta=checkpoint, fronta_cesta=fronta_cesta)
        stav1 = beh1.spust(max_iteracii=1)
        assert stav1.iteracia == 1

        s2 = SystemELA(koren=koren, testovaci_rezim=True)
        beh2 = AutonomnyBeh(s2, checkpoint_cesta=checkpoint, fronta_cesta=fronta_cesta)
        stav2 = beh2.spust(max_iteracii=5, obnov_z_checkpointu=True)
        assert stav2.iteracia >= 2
        # uA nemá byť spracovaná duplicitne
        ids = stav2.dokoncene_ulohy_ids
        assert ids.count("uA") == 1
        assert "uB" in ids


def test_paralelne_spustenie_nezdvoji_checkpoint_stav():
    with tempfile.TemporaryDirectory() as td:
        koren = Path(td)
        checkpoint = koren / "autonomny" / "checkpoint.json"
        fronta = TrvalaFrontaUloh(koren / "autonomny" / "fronta.json")
        for i in range(6):
            fronta.pridaj(f"uloha {i}", uloha_id=f"p{i}")

        s = SystemELA(koren=koren, testovaci_rezim=True)
        beh = AutonomnyBeh(s, checkpoint_cesta=checkpoint, fronta_cesta=fronta.cesta)
        vysledky = []

        def run():
            vysledky.append(beh.spust(max_iteracii=6))

        t1 = threading.Thread(target=run)
        t2 = threading.Thread(target=run)
        t1.start(); t2.start(); t1.join(); t2.join()
        assert len(vysledky) == 2
        # aspoň jedno volanie muselo bežať, druhé môže byť odmietnuté ako už bežiace
        assert any(v.iteracia >= 1 for v in vysledky)
        data = json.loads(checkpoint.read_text(encoding="utf-8"))
        ids = data.get("dokoncene_ulohy_ids", [])
        assert len(ids) == len(set(ids))
        assert data.get("iteracia", 0) >= 1


def test_obnovene_spracovava_sa_sa_vrati_do_fronty():
    with tempfile.TemporaryDirectory() as td:
        koren = Path(td)
        fronta_cesta = koren / "autonomny" / "fronta.json"
        fronta_cesta.parent.mkdir(parents=True, exist_ok=True)
        fronta_cesta.write_text(json.dumps({
            "schema_verzia": 1,
            "ulohy": [{"uloha_id": "u1", "obsah": "x", "stav": "spracovava_sa", "pokusov": 1, "max_pokusov": 3}],
            "dokoncene_ids": []
        }), encoding="utf-8")
        f = TrvalaFrontaUloh(fronta_cesta)
        stav = f.stav()
        assert stav["caka"] == 1
        assert stav["spracovava_sa"] == 0


def test_worker_nepovazuje_uspesne_spracovanie_za_overenie_ciela():
    with tempfile.TemporaryDirectory() as td:
        koren = Path(td)
        fronta_cesta = koren / "autonomny" / "fronta.json"
        fronta = TrvalaFrontaUloh(fronta_cesta)
        fronta.pridaj("spracuj bezpečne", uloha_id="neovereny-ciel")

        system = SystemELA(koren=koren, testovaci_rezim=True)
        spatne_vazby = []
        system.pridaj_spatnu_vazbu = lambda **kwargs: spatne_vazby.append(kwargs)
        worker = AutonomnyBeh(system, fronta_cesta=fronta_cesta, worker_id="worker-test")

        stav = worker.spust(max_iteracii=1)

        assert stav.posledny_vysledok["uspesna"] is True
        assert stav.posledny_vysledok["metadata"]["stav_ciela"] == "neoverene"
        assert spatne_vazby == []
        assert TrvalaFrontaUloh(fronta_cesta).stav()["dokoncene"] == 1
