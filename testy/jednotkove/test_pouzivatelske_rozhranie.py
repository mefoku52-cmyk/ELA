import unittest

from pouzivatelske_rozhranie.rozhranie import (
    ChybaRozhrania,
    RozhraniePouzivatela,
    StavRozhrania,
)


class TestPouzivatelskeRozhranie(unittest.TestCase):

    def setUp(self):
        self.rozhranie = RozhraniePouzivatela()

    def test_vytvorenie_relacie(self):
        stav = self.rozhranie.ziskaj_stav()

        self.assertTrue(stav["identifikator_relacie"])
        self.assertEqual(
            stav["stav"],
            StavRozhrania.PRIPRAVENE.value,
        )

    def test_prijatie_textu(self):
        ziadost = self.rozhranie.prijmi_text("Ahoj ELA")

        self.assertEqual(ziadost.obsah, "Ahoj ELA")
        self.assertEqual(ziadost.typ_vstupu, "text")
        self.assertEqual(
            ziadost.identifikator_relacie,
            self.rozhranie.identifikator_relacie,
        )
        self.assertEqual(
            self.rozhranie.stav,
            StavRozhrania.CAKA_NA_ODPOVED,
        )

    def test_odmietnutie_prazdneho_vstupu(self):
        with self.assertRaises(ChybaRozhrania):
            self.rozhranie.prijmi_text("   ")

    def test_odmietnutie_neplatneho_typu(self):
        with self.assertRaises(ChybaRozhrania):
            self.rozhranie.prijmi_text(None)

    def test_odmietnutie_prilis_dlheho_vstupu(self):
        with self.assertRaises(ChybaRozhrania):
            self.rozhranie.prijmi_text("A" * 20001)

    def test_spracovanie_spravnej_odpovede(self):
        ziadost = self.rozhranie.prijmi_text("Test")

        odpoved = self.rozhranie.spracuj_odpoved({
            "identifikator_ziadosti": ziadost.identifikator,
            "verzia_protokolu": "1.0",
            "obsah": "Odpoved ELA",
            "uspesna": True,
            "kod_chyby": None,
        })

        self.assertEqual(odpoved.obsah, "Odpoved ELA")
        self.assertTrue(odpoved.uspesna)
        self.assertEqual(
            self.rozhranie.stav,
            StavRozhrania.DOKONCENE,
        )

    def test_odmietnutie_cudzej_odpovede(self):
        self.rozhranie.prijmi_text("Test")

        with self.assertRaises(ChybaRozhrania):
            self.rozhranie.spracuj_odpoved({
                "identifikator_ziadosti": "cudzi-identifikator",
                "verzia_protokolu": "1.0",
                "obsah": "Cudzia odpoved",
                "uspesna": True,
            })

    def test_odmietnutie_nepodporovanej_verzie(self):
        ziadost = self.rozhranie.prijmi_text("Test")

        with self.assertRaises(ChybaRozhrania):
            self.rozhranie.spracuj_odpoved({
                "identifikator_ziadosti": ziadost.identifikator,
                "verzia_protokolu": "99.0",
                "obsah": "Test",
                "uspesna": True,
            })

    def test_odmietnutie_neplatneho_json(self):
        self.rozhranie.prijmi_text("Test")

        with self.assertRaises(ChybaRozhrania):
            self.rozhranie.spracuj_odpoved("{neplatny-json")

    def test_odmietnutie_odpovede_bez_ziadosti(self):
        with self.assertRaises(ChybaRozhrania):
            self.rozhranie.spracuj_odpoved({})

    def test_neuspesna_odpoved(self):
        ziadost = self.rozhranie.prijmi_text("Test")

        odpoved = self.rozhranie.spracuj_odpoved({
            "identifikator_ziadosti": ziadost.identifikator,
            "verzia_protokolu": "1.0",
            "obsah": "Chyba spracovania",
            "uspesna": False,
            "kod_chyby": "SPRACOVANIE_ZLYHALO",
        })

        self.assertFalse(odpoved.uspesna)
        self.assertEqual(
            self.rozhranie.stav,
            StavRozhrania.CHYBA,
        )

    def test_ukoncenie_relacie(self):
        self.rozhranie.prijmi_text("Test")
        self.rozhranie.ukonci_relaciu()

        self.assertEqual(
            self.rozhranie.stav,
            StavRozhrania.UKONCENE,
        )
        self.assertIsNone(self.rozhranie.posledna_ziadost)

    def test_po_ukonceni_nie_je_mozne_prijimat_vstup(self):
        self.rozhranie.ukonci_relaciu()

        with self.assertRaises(ChybaRozhrania):
            self.rozhranie.prijmi_text("Dalsi vstup")


if __name__ == "__main__":
    unittest.main()
