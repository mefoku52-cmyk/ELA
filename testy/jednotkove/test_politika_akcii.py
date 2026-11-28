import unittest

from bezpecnost.ochrana_akcii.politika_akcii import rozhodni_o_akcii


class TestPolitikaAkcii(unittest.TestCase):
    def test_citanie_je_povolene(self):
        rozhodnutie = rozhodni_o_akcii("citanie")
        self.assertTrue(rozhodnutie.povolene)

    def test_neznama_akcia_sa_odmietne(self):
        rozhodnutie = rozhodni_o_akcii("spusti_cokolvek")
        self.assertFalse(rozhodnutie.povolene)

    def test_hardver_predvolene_vypnuty(self):
        rozhodnutie = rozhodni_o_akcii(
            "hardver",
            rezim_len_na_citanie=False,
            schvalene=True,
        )
        self.assertFalse(rozhodnutie.povolene)

    def test_externy_model_predvolene_vypnuty(self):
        rozhodnutie = rozhodni_o_akcii(
            "externy_model",
            rezim_len_na_citanie=False,
            schvalene=True,
        )
        self.assertFalse(rozhodnutie.povolene)

    def test_zapis_vyzaduje_schvalenie(self):
        rozhodnutie = rozhodni_o_akcii(
            "zapis",
            rezim_len_na_citanie=False,
        )
        self.assertFalse(rozhodnutie.povolene)

    def test_schvaleny_zapis_moze_prejst(self):
        rozhodnutie = rozhodni_o_akcii(
            "zapis",
            rezim_len_na_citanie=False,
            schvalene=True,
        )
        self.assertTrue(rozhodnutie.povolene)

    def test_rezim_citania_ma_prednost(self):
        rozhodnutie = rozhodni_o_akcii(
            "zapis",
            rezim_len_na_citanie=True,
            schvalene=True,
        )
        self.assertFalse(rozhodnutie.povolene)


if __name__ == "__main__":
    unittest.main()
