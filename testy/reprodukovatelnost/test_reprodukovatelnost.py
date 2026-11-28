import tempfile
import unittest
from pathlib import Path

from behove_prostredie.orchestrator import SystemELA
from behove_prostredie.ulohy.spravca import SpravcaUloh


class TestReprodukovatelnost(unittest.TestCase):
    def test_opakovany_beh_stabilny(self):
        with tempfile.TemporaryDirectory() as td:
            s = SystemELA(Path(td), testovaci_rezim=True)
            v1 = s.spracuj_pozadavku("test stabilita", identifikator_relacie="r")
            v2 = s.spracuj_pozadavku("test stabilita", identifikator_relacie="r")
            self.assertEqual(v1.stav, v2.stav)
            self.assertTrue(v1.uspesna and v2.uspesna)
            nazvy1 = [k.nazov_kroku for k in v1.kroky]
            nazvy2 = [k.nazov_kroku for k in v2.kroky]
            self.assertEqual(nazvy1, nazvy2)

    def test_ulohy_opakovanie(self):
        su = SpravcaUloh()
        stav = {"n": 0}
        def f():
            stav["n"] += 1
            if stav["n"] < 2:
                raise RuntimeError("fail")
            return "ok"
        r = su.spusti_s_opakovanim(f, max_pokusov=3)
        self.assertTrue(r.uspesna)
        self.assertEqual(r.pokusy, 2)


if __name__ == "__main__":
    unittest.main()
