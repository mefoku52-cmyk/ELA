import unittest

from jadro.planovanie.graf_zavislosti import usporiadaj_fazy


class TestGrafZavislosti(unittest.TestCase):
    def test_zachova_poradie_a_zavislosti(self):
        graf = {
            "testy": ["implementacia"],
            "implementacia": ["navrh"],
            "navrh": [],
            "report": ["testy"],
        }
        poradie = usporiadaj_fazy(graf)
        pozicia = {faza: i for i, faza in enumerate(poradie)}

        for faza, predchodcovia in graf.items():
            for predchodca in predchodcovia:
                self.assertLess(pozicia[predchodca], pozicia[faza])

    def test_odmietne_neznamu_zavislost(self):
        with self.assertRaises(ValueError):
            usporiadaj_fazy({"A": ["NEEXISTUJE"]})

    def test_odmietne_cyklus(self):
        with self.assertRaises(ValueError):
            usporiadaj_fazy({"A": ["B"], "B": ["A"]})

    def test_odmietne_sebazavislost(self):
        with self.assertRaises(ValueError):
            usporiadaj_fazy({"A": ["A"]})


if __name__ == "__main__":
    unittest.main()
