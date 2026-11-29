import tempfile
import threading
from pathlib import Path

from behove_prostredie.autonomny_beh import AutonomnyBeh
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
