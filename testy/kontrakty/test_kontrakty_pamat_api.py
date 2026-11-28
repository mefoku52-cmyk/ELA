import tempfile
import unittest
from pathlib import Path

from pamat.sprava.spravca import SpravcaPamate
from pamat.rozhranie.modely import TypPamate
from vstupny_bod import vytvor_system, vytvor_api


class TestKontrakty(unittest.TestCase):
    def test_pamat_ukladanie_a_vyhladavanie(self):
        with tempfile.TemporaryDirectory() as td:
            pm = SpravcaPamate(Path(td), testovaci_rezim=True)
            z = pm.uloz_dlhodobo(TypPamate.SEMANTICKA.value, "fakt o svete", {"k": "v"}, "test", 0.9)
            self.assertIsNotNone(z.identifikator)
            n = pm.dlhodoba.nacitaj(z.identifikator)
            self.assertIsNotNone(n)
            self.assertEqual(n.obsah, "fakt o svete")
            # deduplikácia
            z2 = pm.uloz_dlhodobo(TypPamate.SEMANTICKA.value, "fakt o svete", {"k": "v"}, "test", 0.9)
            self.assertEqual(z.identifikator, z2.identifikator)

    def test_pracovna_pamat_kapacita(self):
        with tempfile.TemporaryDirectory() as td:
            pm = SpravcaPamate(Path(td), testovaci_rezim=True)
            pm.pracovna.kapacita = 3
            for i in range(10):
                pm.zaznamenaj_pracovne(f"polozka {i}")
            self.assertLessEqual(pm.pracovna.velkost, 3)

    def test_api_validacia_a_autorizacia(self):
        with tempfile.TemporaryDirectory() as td:
            sys = vytvor_system(td, testovaci_rezim=True)
            api = vytvor_api(sys)
            r = api.poziadavka("", identifikator_relacie="r1")
            self.assertFalse(r.uspesna)
            self.assertEqual(r.kod, 400)
            r2 = api.poziadavka("Ahoj", identifikator_relacie="r1")
            self.assertTrue(r2.uspesna)
            self.assertEqual(r2.kod, 200)


if __name__ == "__main__":
    unittest.main()
