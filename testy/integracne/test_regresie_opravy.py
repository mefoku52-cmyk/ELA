import tempfile
import threading
from pathlib import Path

from behove_prostredie.autonomny_beh import AutonomnyBeh
from behove_prostredie.executor.executor import StavAkcie, VysledokAkcie
from behove_prostredie.orchestrator import SystemELA


def test_vykonanie_neuspesne_nie_je_uspech():
    with tempfile.TemporaryDirectory() as td:
        s = SystemELA(Path(td), testovaci_rezim=True)

        def fail(navrh, schvalene=False, handler=None, timeout_s=None):
            return VysledokAkcie("e1", navrh.identifikator, StavAkcie.CHYBA.value, "simulovana chyba", None)

        s.executor.vykonaj = fail
        r = s.spracuj_pozadavku("ahoj")
        assert r.uspesna is False
        assert r.stav == "chyba"
        assert r.kod_chyby == "VYKONANIE_NEUSPESNE"
        vyk = [k for k in r.kroky if k.nazov_kroku == "vykonanie"][0]
        assert vyk.uspesny is False
        # P1: model seba nesmie tvrdit uspesne spracovanie pri finalnom zlyhani
        assert s.model_seba.stav("spracovanie_pozadavky").stav != "overene"
        assert r.metadata.get("model_seba", {}).get("spracovanie_pozadavky") != "overene"


def test_dlhodoba_pamat_vypnuta_nespusti_spracovanie():
    with tempfile.TemporaryDirectory() as td:
        koren = Path(td)
        cfg = koren / "konfiguracia"
        cfg.mkdir(parents=True)
        (cfg / "vychodzie_hodnoty.toml").write_text(
            "[projekt]\nnazov='ELA-AV0.1'\n[bezpecnost]\nexterne_modely=false\nhardverove_akcie=false\nvyzadovat_schvalenie_akcie=true\n[pamat]\ndlhodoba_povolena=false\n",
            encoding="utf-8",
        )
        s = SystemELA(koren, testovaci_rezim=True)
        r = s.spracuj_pozadavku("Ahoj bez pamate")
        assert r.uspesna is True
        assert r.stav == "dokoncena"
        assert r.metadata.get("dlhodoba_pamat_povolena") is False
        assert r.metadata.get("epizoda_id") is None
        assert r.metadata.get("poznatok_id") is None
        krok = [k for k in r.kroky if k.nazov_kroku == "dlhodoba_pamat"][0]
        assert krok.uspesny is True
        assert krok.vystup.get("ulozene") is False
        assert not (koren / "ulozisko" / "data" / "dlhodoba_pamat_test.json").exists()


def test_spatna_vazba_pri_vypnutej_dlhodobej_pamati_je_pravdiva():
    with tempfile.TemporaryDirectory() as td:
        koren = Path(td)
        cfg = koren / "konfiguracia"
        cfg.mkdir(parents=True)
        (cfg / "vychodzie_hodnoty.toml").write_text(
            "[projekt]\nnazov='ELA-AV0.1'\n[bezpecnost]\nexterne_modely=false\nhardverove_akcie=false\nvyzadovat_schvalenie_akcie=true\n[pamat]\ndlhodoba_povolena=false\n",
            encoding="utf-8",
        )
        s = SystemELA(koren, testovaci_rezim=True)
        vys = s.pridaj_spatnu_vazbu("pozitivne", komentar="ok", ciel_id=None, kontext="test")
        assert vys["ucenie"]["uspesne"] is False
        assert vys["ucenie"]["zamietnute"] is True
        assert vys["ucenie"]["metadata"].get("perzistovane") is False


def test_navrh_zlepsenia_pri_vypnutej_dlhodobej_pamati_je_procesny():
    with tempfile.TemporaryDirectory() as td:
        koren = Path(td)
        cfg = koren / "konfiguracia"
        cfg.mkdir(parents=True)
        (cfg / "vychodzie_hodnoty.toml").write_text(
            "[projekt]\nnazov='ELA-AV0.1'\n[bezpecnost]\nexterne_modely=false\nhardverove_akcie=false\nvyzadovat_schvalenie_akcie=true\n[pamat]\ndlhodoba_povolena=false\n",
            encoding="utf-8",
        )
        s = SystemELA(koren, testovaci_rezim=True)
        n = s.poznatky.navrhni_zlepsenie("zlepsit interpretaciu", oblast="kognicia")
        assert n.stav == "navrh"
        assert n.perzistovane is False
        assert n.ulozny_rezim == "procesny"
        assert n.poznatok_id is None
        assert n.metadata.get("perzistovane") is False
        assert n.metadata.get("ulozny_rezim") == "procesny"
        assert n.metadata.get("perzistencia_dovod") == "dlhodoba_pamat_vypnuta"
        assert len(s.poznatky.navrhy) == 1
        # nič sa nesmie perzistovať do dlhodobej pamäte
        assert s.pamat.vyhladaj_dlhodobo("Návrh zlepšenia") == []
        assert not (koren / "ulozisko" / "data" / "dlhodoba_pamat_test.json").exists()


def test_autonomny_beh_respektuje_bezpecnost_a_stop():
    with tempfile.TemporaryDirectory() as td:
        s = SystemELA(Path(td), testovaci_rezim=True)
        stop = threading.Event()
        beh = AutonomnyBeh(s, stop_event=stop)

        def gen(i, _):
            if i == 3:
                stop.set()
            return f"bezpecny krok {i}"

        stav = beh.spust(generator_vstupu=gen, max_iteracii=10, interval_s=0.01, schvalene=False)
        assert stav.iteracia >= 1
        assert stav.iteracia <= 3
        assert stav.bezi is False
        # autonómny cyklus nesmie zapnúť zápis/hardvér cez config
        assert s.konfiguracia.bezpecnost.hardverove_akcie is False
        assert s.konfiguracia.bezpecnost.externe_modely is False


def test_autonomny_beh_presignalizovany_stop():
    with tempfile.TemporaryDirectory() as td:
        s = SystemELA(Path(td), testovaci_rezim=True)
        stop = threading.Event()
        stop.set()
        beh = AutonomnyBeh(s, stop_event=stop)
        stav = beh.spust(vstupy=["nemalo by bezat"], max_iteracii=5)
        assert stav.iteracia == 0
        assert stav.bezi is False
        assert stav.posledny_vysledok is None
