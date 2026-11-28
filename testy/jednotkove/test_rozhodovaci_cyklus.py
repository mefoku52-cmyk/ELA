import unittest
from nastroje.diagnostika.rozhodovaci_cyklus import vyhodnot

class TestRozhodovaciCyklus(unittest.TestCase):
    def test_akcie_zostavaju_vypnute(self):
        result = vyhodnot()
        self.assertEqual(result["mode"], "READ_ONLY")
        self.assertFalse(result["security"]["vykonávanie_akcií_povolené"])
        self.assertFalse(result["security"]["externe_modely"])
        self.assertFalse(result["security"]["hardverove_akcie"])
        self.assertTrue(result["security"]["vyzadovat_schvalenie_akcie"])

if __name__ == "__main__":
    unittest.main()
