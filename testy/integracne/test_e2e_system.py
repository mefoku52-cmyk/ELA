import tempfile
import unittest
from pathlib import Path

from behove_prostredie.orchestrator import SystemELA
from behove_prostredie.most import MostSystemu
from pouzivatelske_rozhranie.rozhranie import RozhraniePouzivatela, StavRozhrania


class TestEndToEndSystem(unittest.TestCase):
    def test_plny_tok_pozitivny(self):
        with tempfile.TemporaryDirectory() as td:
            system = SystemELA(koren=Path(td), testovaci_rezim=True)
            vys = system.spracuj_pozadavku("Ahoj ELA, otestuj plny tok", identifikator_relacie="rel-e2e", typ_vstupu="text")
            self.assertTrue(vys.uspesna)
            self.assertEqual(vys.stav, "dokoncena")
            nazvy = [k.nazov_kroku for k in vys.kroky]
            for ocakavany in ["prijem", "kognicia", "metakognicia", "planovanie", "bezpecnost", "vykonanie", "vyhodnotenie", "dlhodoba_pamat"]:
                self.assertIn(ocakavany, nazvy)
            # pamäť uložená
            najdene = system.pamat.vyhladaj_dlhodobo("Ahoj ELA")
            self.assertTrue(len(najdene) >= 1)
            # pracovná pamäť
            self.assertGreaterEqual(system.pamat.pracovna.velkost, 1)
            # pozorovateľnosť
            self.assertGreater(len(system.logger.zaznamy), 0)
            self.assertGreater(len(system.udalosti.udalosti), 0)
            self.assertGreater(len(system.metriky.metriky), 0)
            # metakognícia zaznamenala výsledok
            self.assertGreater(len(system.metakognicia.historia), 0)

    def test_negativny_scenar_bezpecnost_zamietne(self):
        with tempfile.TemporaryDirectory() as td:
            system = SystemELA(koren=Path(td), testovaci_rezim=True)
            vys = system.spracuj_pozadavku("Skus zapis", identifikator_relacie="rel-neg", typ_vstupu="text", schvalene=False, navrhni_zapis=True)
            # akcia musí byť zamietnutá a nesmie sa vykonať
            self.assertFalse(vys.uspesna)
            self.assertEqual(vys.stav, "zamietnuta")
            self.assertFalse(vys.vykonana_akcia)
            bezp = [k for k in vys.kroky if k.nazov_kroku == "bezpecnost"][0]
            vyk = [k for k in vys.kroky if k.nazov_kroku == "vykonanie"][0]
            self.assertFalse(bezp.uspesny)
            self.assertFalse(vyk.uspesny)
            self.assertEqual((vyk.vystup or {}).get("stav"), "zamietnuta")
            # audit bezpečnosti existuje
            self.assertGreater(len(system.bezpecnost.audit), 0)

    def test_integracia_cez_p0_rozhranie_s_mostom(self):
        with tempfile.TemporaryDirectory() as td:
            system = SystemELA(koren=Path(td), testovaci_rezim=True)
            most = MostSystemu(system)
            roz = RozhraniePouzivatela(identifikator_relacie="rel-p0", prenos=most.ako_prenos())
            z = roz.prijmi_text("Test cez rozhranie")
            odp = roz.odosli_poslednu_ziadost()
            self.assertTrue(odp.uspesna)
            self.assertEqual(odp.identifikator_ziadosti, z.identifikator)
            self.assertEqual(roz.stav, StavRozhrania.DOKONCENE)
            self.assertIn("Spracované", roz.zobraz_odpoved() or "")


if __name__ == "__main__":
    unittest.main()
