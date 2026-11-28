import tempfile
import unittest
from pathlib import Path

from adaptery.openai.adapter import OpenAIAdapter
from adaptery.model_externy.rozhranie import PoziadavkaNaModel
from adaptery.opencode.rozhranie import OpenCodeRozhranie, ProjektovyKontext
from vstupny_bod import vytvor_system, vytvor_api
from pamat.pracovna.pamat import PracovnaPamat
from pamat.rozhranie.modely import ZaznamPamate, TypPamate


class TestPripravaIntegracie(unittest.TestCase):
    def test_openai_predvolene_vypnuty(self):
        a = OpenAIAdapter(povolene=False)
        self.assertFalse(a.je_povoleny())
        r = a.odosli(PoziadavkaNaModel("test"))
        self.assertFalse(r.uspesna)
        self.assertEqual(r.kod_chyby, "EXTERNY_MODEL_VYPNUTY")

    def test_opencode_rozhranie_pripravene(self):
        oc = OpenCodeRozhranie()
        st = oc.stav_integracie()
        self.assertFalse(st["aktivna"])
        self.assertTrue(st["pripravene"])
        rel = oc.vytvor_relaciu(ProjektovyKontext("p1", "/tmp/p1"))
        self.assertEqual(len(oc.zoznam_relacii()), 1)


class TestObservabilityAUcenie(unittest.TestCase):
    def test_observability_zachytava_tok(self):
        with tempfile.TemporaryDirectory() as td:
            sys = vytvor_system(td, testovaci_rezim=True)
            sys.spracuj_pozadavku("pozorovanie", identifikator_relacie="r")
            stav = sys.diagnostika.stav(sys.zivotny_cyklus.zdravotny_stav())
            self.assertGreater(stav["logy"], 0)
            self.assertGreater(stav["udalosti"], 0)
            self.assertGreater(stav["metryky"]["pocet"], 0)
            self.assertIn("kognicia", stav["komponenty"])

    def test_ucenie_uklada_poznatky(self):
        with tempfile.TemporaryDirectory() as td:
            sys = vytvor_system(td, testovaci_rezim=True)
            sys.spracuj_pozadavku("ucenie", identifikator_relacie="r")
            n = sys.poznatky.navrhni_zlepsenie("zlepsit interpretaciu", oblast="kognicia")
            self.assertEqual(n.stav, "navrh")
            najdene = sys.pamat.vyhladaj_dlhodobo("Návrh zlepšenia")
            self.assertTrue(len(najdene) >= 1)


if __name__ == "__main__":
    unittest.main()
