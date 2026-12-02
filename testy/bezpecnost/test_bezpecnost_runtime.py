import tempfile
import unittest
from pathlib import Path

from jadro.spolocne.config import nacitaj_konfiguraciu
from bezpecnost.runtime.kontrola import BezpecnostnyRuntime
from behove_prostredie.executor.executor import Executor, StavAkcie
from jadro.spolocne.kontrakty import NavrhAkcie, novy_id


class TestBezpecnostRuntime(unittest.TestCase):
    def setUp(self):
        self.cfg = nacitaj_konfiguraciu(Path('/data/data/com.termux/files/home/ELA-AV0.1'))
        self.rt = BezpecnostnyRuntime(self.cfg)

    def test_predvolene_hodnoty(self):
        self.assertFalse(self.rt.externe_modely)
        self.assertFalse(self.rt.hardverove_akcie)
        self.assertTrue(self.rt.vyzadovat_schvalenie)
        self.assertTrue(self.rt.rezim_len_na_citanie)

    def test_externy_model_vypnuty(self):
        v = self.rt.skontroluj_akciu("externy_model", schvalene=True)
        self.assertFalse(v.povolene)

    def test_hardver_vypnuty(self):
        v = self.rt.skontroluj_akciu("hardver", schvalene=True)
        self.assertFalse(v.povolene)

    def test_zapis_v_readonly_zamietnuty(self):
        v = self.rt.skontroluj_akciu("zapis", schvalene=True)
        self.assertFalse(v.povolene)

    def test_nudzove_zastavenie_blokuje(self):
        self.rt.aktivuj_nudzove_zastavenie("test")
        v = self.rt.skontroluj_akciu("citanie")
        self.assertFalse(v.povolene)
        self.rt.deaktivuj_nudzove_zastavenie()
        v2 = self.rt.skontroluj_akciu("citanie")
        self.assertTrue(v2.povolene)

    def test_executor_nevykona_pri_zamietnuti(self):
        ex = Executor(self.rt)
        navrh = NavrhAkcie(novy_id("a"), "externy_model", {}, "test")
        vys = ex.vykonaj(navrh, schvalene=True)
        self.assertEqual(vys.stav, StavAkcie.ZAMIETNUTA.value)
        self.assertEqual(len(ex.historia), 1)

    def test_executor_citanie_dodaneho_vstupu_ma_vysledok_a_zdroj(self):
        ex = Executor(self.rt)
        navrh = NavrhAkcie(novy_id("a"), "citanie", {"obsah": "pôvodný vstup"}, "test")
        vys = ex.vykonaj(navrh)
        self.assertEqual(vys.stav, StavAkcie.USPESNA.value)
        self.assertEqual(vys.vystup.get("obsah"), "pôvodný vstup")
        self.assertEqual(vys.vystup.get("zdroj"), "vstup_pouzivatela")

    def test_executor_citanie_bez_dodaneho_obsahu_neuspeje(self):
        ex = Executor(self.rt)
        navrh = NavrhAkcie(novy_id("a"), "citanie", {"x": 1}, "test")
        vys = ex.vykonaj(navrh)
        self.assertEqual(vys.stav, StavAkcie.CHYBA.value)
        self.assertIsNone(vys.vystup.get("obsah"))
        self.assertIsNone(vys.vystup.get("zdroj"))

    def test_executor_citanie_uspeje_len_s_obsahom_a_zdrojom(self):
        ex = Executor(self.rt)
        navrh = NavrhAkcie(novy_id("a"), "citanie", {"x": 1}, "test")
        vys = ex.vykonaj(
            navrh,
            handler=lambda _: {"obsah": "text", "zdroj": "subor:test.txt"},
        )
        self.assertEqual(vys.stav, StavAkcie.USPESNA.value)


if __name__ == "__main__":
    unittest.main()
