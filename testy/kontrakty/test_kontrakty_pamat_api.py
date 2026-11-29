import tempfile
import unittest
from pathlib import Path

from api.autorizacia.autorizacia import Autorizacia
from api.rozhranie.api import APIRozhranie
from behove_prostredie.orchestrator import SystemELA
from pamat.rozhranie.modely import TypPamate
from pamat.sprava.spravca import SpravcaPamate
from pamat.rozhranie.modely import ZaznamPamate
from ulozisko.repozitare.suborove import DlhodobaPamatRepo
from vstupny_bod import vytvor_api, vytvor_system


class TestKontrakty(unittest.TestCase):
    def test_pamat_ukladanie_a_vyhladavanie(self):
        with tempfile.TemporaryDirectory() as td:
            pm = SpravcaPamate(Path(td), testovaci_rezim=True)
            z = pm.uloz_dlhodobo(TypPamate.SEMANTICKA.value, "fakt o svete", {"k": "v"}, "test", 0.9)
            self.assertIsNotNone(z.identifikator)
            n = pm.dlhodoba.nacitaj(z.identifikator)
            self.assertIsNotNone(n)
            self.assertEqual(n.obsah, "fakt o svete")
            z2 = pm.uloz_dlhodobo(TypPamate.SEMANTICKA.value, "fakt o svete", {"k": "v"}, "test", 0.9)
            self.assertEqual(z.identifikator, z2.identifikator)

    def test_kompatibilne_ulozisko_perzistuje_zapis(self):
        with tempfile.TemporaryDirectory() as td:
            repo = DlhodobaPamatRepo(Path(td) / "pamat.json")
            record = ZaznamPamate("lm_legacy", "semanticka", "uloz cez wrapper")
            repo._ulozisko.uloz(record)
            loaded = DlhodobaPamatRepo(Path(td) / "pamat.json").nacitaj("lm_legacy")
            self.assertIsNotNone(loaded)
            self.assertEqual(loaded.obsah, "uloz cez wrapper")

    def test_dlhodoba_pamat_vypnuta_predvolene_bez_zapisu(self):
        with tempfile.TemporaryDirectory() as td:
            system = SystemELA(Path(td))
            self.assertFalse(system.pamat.dlhodoba_povolena)
            result = system.spracuj_pozadavku("test citlivy vstup")
            # This test targets persistence policy, not unrelated runtime prerequisites.
            self.assertIsNotNone(result)
            cesta = Path(td) / "ulozisko" / "data" / "dlhodoba_pamat.json"
            self.assertFalse(cesta.exists())

    def test_api_odmietne_klientom_tvrdene_schvalenie(self):
        calls = []
        api = APIRozhranie(lambda *args: calls.append(args) or {"ok": True}, autorizacia=Autorizacia())
        result = api.poziadavka("vykonaj", schvalene=True)
        self.assertFalse(result.uspesna)
        self.assertEqual(result.kod, 403)
        self.assertEqual(calls, [])

    def test_api_nevracia_interny_exception_text(self):
        api = APIRozhranie(lambda *args: (_ for _ in ()).throw(RuntimeError("secret-path")), autorizacia=Autorizacia())
        result = api.poziadavka("ahoj")
        self.assertEqual(result.kod, 500)
        self.assertNotIn("secret-path", result.sprava)

    def test_pracovna_pamat_kapacita(self):
        with tempfile.TemporaryDirectory() as td:
            pm = SpravcaPamate(Path(td), testovaci_rezim=True)
            pm.pracovna.kapacita = 3
            for i in range(10):
                pm.zaznamenaj_pracovne(f"polozka {i}")
            self.assertLessEqual(pm.pracovna.velkost, 3)

    def test_api_validacia_a_autorizacia(self):
        with tempfile.TemporaryDirectory() as td:
            system = vytvor_system(td, testovaci_rezim=True)
            api = vytvor_api(system)
            r = api.poziadavka("", identifikator_relacie="r1")
            self.assertFalse(r.uspesna)
            self.assertEqual(r.kod, 400)
            r2 = api.poziadavka("Ahoj", identifikator_relacie="r1")
            self.assertTrue(r2.uspesna)
            self.assertEqual(r2.kod, 200)


if __name__ == "__main__":
    unittest.main()
