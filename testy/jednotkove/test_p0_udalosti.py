import unittest

from pouzivatelske_rozhranie.udalosti import (
    KomunikacnaUdalost,
    SledovacUdalosti,
    StavUdalosti,
    TypUdalosti,
)


class TestSledovacUdalosti(unittest.TestCase):

    def setUp(self):
        self.sledovac = SledovacUdalosti("relacia-1")

    def test_pociatocny_stav(self):
        self.assertEqual(self.sledovac.udalosti, [])
        self.assertIsNone(self.sledovac.posledna_udalost())

    def test_zaznamenaj_zaciatok(self):
        udalost = self.sledovac.zaznamenaj_zaciatok(
            TypUdalosti.PRIJEM_VSTUPU
        )
        self.assertIsInstance(udalost, KomunikacnaUdalost)
        self.assertEqual(udalost.stav, StavUdalosti.PREBIEHA.value)
        self.assertEqual(udalost.typ, "prijem_vstupu")
        self.assertEqual(udalost.identifikator_relacie, "relacia-1")
        self.assertIsNone(udalost.chyba)
        self.assertEqual(len(self.sledovac.udalosti), 1)
        self.assertEqual(self.sledovac.posledna_udalost(), udalost)

    def test_zaznamenaj_uspech(self):
        udalost = self.sledovac.zaznamenaj_uspech(
            TypUdalosti.VALIDACIA
        )
        self.assertEqual(udalost.stav, StavUdalosti.USPESNA.value)
        self.assertEqual(udalost.typ, "validacia")
        self.assertIsNone(udalost.chyba)

    def test_zaznamenaj_neuspech(self):
        udalost = self.sledovac.zaznamenaj_neuspech(
            TypUdalosti.ROZPOZNAVANIE,
            "Backend nie je pripojeny",
        )
        self.assertEqual(udalost.stav, StavUdalosti.NEUSPESNA.value)
        self.assertEqual(udalost.chyba, "Backend nie je pripojeny")

    def test_zaznamenaj_preskocenie(self):
        udalost = self.sledovac.zaznamenaj_preskocenie(
            TypUdalosti.SYNTÉZA_RECI
        )
        self.assertEqual(udalost.stav, StavUdalosti.PRESKOCENA.value)

    def test_zaznamenaj_s_detailom(self):
        detail = {"vstup": "audio", "mime": "audio/wav"}
        udalost = self.sledovac.zaznamenaj_uspech(
            TypUdalosti.VALIDACIA,
            detail=detail,
        )
        self.assertEqual(udalost.detail, detail)

    def test_udalosti_typu(self):
        self.sledovac.zaznamenaj_uspech(TypUdalosti.VALIDACIA)
        self.sledovac.zaznamenaj_neuspech(
            TypUdalosti.ROZPOZNAVANIE, "zlyhalo"
        )
        self.sledovac.zaznamenaj_uspech(TypUdalosti.VALIDACIA)

        validacie = self.sledovac.udalosti_typu(TypUdalosti.VALIDACIA)
        self.assertEqual(len(validacie), 2)

        rozpoznavanie = self.sledovac.udalosti_typu(
            TypUdalosti.ROZPOZNAVANIE
        )
        self.assertEqual(len(rozpoznavanie), 1)

    def test_ma_neuspesnu_udalost(self):
        self.assertFalse(self.sledovac.ma_neuspesnu_udalost())

        self.sledovac.zaznamenaj_uspech(TypUdalosti.VALIDACIA)
        self.assertFalse(self.sledovac.ma_neuspesnu_udalost())

        self.sledovac.zaznamenaj_neuspech(
            TypUdalosti.ROZPOZNAVANIE, "zlyhalo"
        )
        self.assertTrue(self.sledovac.ma_neuspesnu_udalost())

    def test_vymaz(self):
        self.sledovac.zaznamenaj_uspech(TypUdalosti.VALIDACIA)
        self.sledovac.zaznamenaj_uspech(TypUdalosti.SPRACOVANIE)
        self.assertEqual(len(self.sledovac.udalosti), 2)

        self.sledovac.vymaz()
        self.assertEqual(self.sledovac.udalosti, [])
        self.assertIsNone(self.sledovac.posledna_udalost())

    def test_cely_tok_multimodalnej_komunikacie(self):
        """Simuluje kompletný multimodálny tok s chybou."""
        # 1. prijem vstupu
        self.sledovac.zaznamenaj_zaciatok(TypUdalosti.PRIJEM_VSTUPU)
        self.sledovac.zaznamenaj_uspech(TypUdalosti.PRIJEM_VSTUPU)

        # 2. validacia
        self.sledovac.zaznamenaj_uspech(TypUdalosti.VALIDACIA)

        # 3. rozpoznavanie - zlyha
        self.sledovac.zaznamenaj_zaciatok(TypUdalosti.ROZPOZNAVANIE)
        self.sledovac.zaznamenaj_neuspech(
            TypUdalosti.ROZPOZNAVANIE,
            "Backend nie je dostupny",
        )

        # 4. spracovanie - preskocene
        self.sledovac.zaznamenaj_preskocenie(TypUdalosti.SPRACOVANIE)

        # kontrola: 6 udalosti = 2 prijem + 1 validacia + 2 rozpoznavanie + 1 preskocenie
        self.assertEqual(len(self.sledovac.udalosti), 6)
        self.assertTrue(self.sledovac.ma_neuspesnu_udalost())

        rozpoznavanie = self.sledovac.udalosti_typu(
            TypUdalosti.ROZPOZNAVANIE
        )
        self.assertEqual(len(rozpoznavanie), 2)
        self.assertEqual(rozpoznavanie[0].stav, StavUdalosti.PREBIEHA.value)
        self.assertEqual(rozpoznavanie[1].stav, StavUdalosti.NEUSPESNA.value)

    def test_ako_slovnik(self):
        udalost = self.sledovac.zaznamenaj_uspech(
            TypUdalosti.SPRACOVANIE,
            detail={"kluc": "hodnota"},
        )
        slovnik = udalost.ako_slovnik()
        self.assertIn("identifikator", slovnik)
        self.assertIn("identifikator_relacie", slovnik)
        self.assertIn("typ", slovnik)
        self.assertIn("stav", slovnik)
        self.assertIn("cas", slovnik)
        self.assertEqual(slovnik["detail"], {"kluc": "hodnota"})


if __name__ == "__main__":
    unittest.main()
