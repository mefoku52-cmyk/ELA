import json
import unittest

from pouzivatelske_rozhranie.chyby import (
    KomunikaciaNedostupna,
    NeplatnaOdpoved,
    RelaciaUkoncena,
)
from pouzivatelske_rozhranie.formatovanie_vystupu import (
    FormatovacVystupu,
)
from pouzivatelske_rozhranie.klient_komunikacie import (
    KlientKomunikacie,
)
from pouzivatelske_rozhranie.model_sprav import (
    OdpovedEla,
    StavRozhrania,
    ZiadostPouzivatela,
)
from pouzivatelske_rozhranie.overenie_vstupov import (
    over_identifikator,
    over_text,
)
from pouzivatelske_rozhranie.riadiaca_sluzba import (
    RiadiacaSluzbaRozhrania,
)
from pouzivatelske_rozhranie.rozhranie import (
    RozhraniePouzivatela,
    vytvor_rozhranie,
)
from pouzivatelske_rozhranie.spracovanie_odpovedi import (
    SpracovatelOdpovedi,
)
from pouzivatelske_rozhranie.sprava_relacii import (
    SpravcaRelacie,
)
from pouzivatelske_rozhranie.tvorba_ziadosti import (
    TvorcaZiadosti,
)


class TestIntegraciaP0(unittest.TestCase):

    def test_import_vsetkych_modulov(self):
        self.assertTrue(callable(over_text))
        self.assertTrue(callable(over_identifikator))
        self.assertTrue(callable(TvorcaZiadosti))
        self.assertTrue(callable(SpravcaRelacie))
        self.assertTrue(callable(SpracovatelOdpovedi))
        self.assertTrue(callable(FormatovacVystupu))
        self.assertTrue(callable(KlientKomunikacie))
        self.assertTrue(callable(RiadiacaSluzbaRozhrania))

    def test_overenie_textu(self):
        self.assertEqual(over_text("  Ahoj  "), "Ahoj")
        self.assertEqual(
            over_identifikator(" relacia-1 ", "relacia"),
            "relacia-1",
        )

    def test_tvorba_ziadosti(self):
        tvorca = TvorcaZiadosti()
        ziadost = tvorca.vytvor_textovu_ziadost(
            "relacia-1",
            "Testovacia sprava",
        )

        self.assertIsInstance(ziadost, ZiadostPouzivatela)
        self.assertEqual(ziadost.identifikator_relacie, "relacia-1")
        self.assertEqual(ziadost.obsah, "Testovacia sprava")

    def test_json_ziadosti(self):
        ziadost = TvorcaZiadosti().vytvor_textovu_ziadost(
            "relacia-1",
            "Slovenský text",
        )

        data = json.loads(ziadost.ako_json())

        self.assertEqual(data["obsah"], "Slovenský text")
        self.assertEqual(data["verzia_protokolu"], "1.0")

    def test_klient_bez_prenosu(self):
        klient = KlientKomunikacie()

        ziadost = TvorcaZiadosti().vytvor_textovu_ziadost(
            "relacia-1",
            "Test",
        )

        with self.assertRaises(KomunikaciaNedostupna):
            klient.odosli(ziadost)

    def test_odpojenie_klienta(self):
        klient = KlientKomunikacie(lambda data: data)
        self.assertTrue(klient.je_pripojeny)

        klient.odpoj()

        self.assertFalse(klient.je_pripojeny)

    def test_cely_tok_komunikacie(self):
        def simulovana_p1(data):
            return {
                "identifikator_ziadosti": data["identifikator"],
                "verzia_protokolu": "1.0",
                "obsah": "Odpoveď simulovanej P1",
                "uspesna": True,
                "kod_chyby": None,
            }

        rozhranie = vytvor_rozhranie(prenos=simulovana_p1)

        ziadost = rozhranie.prijmi_text("Požiadavka používateľa")
        odpoved = rozhranie.odosli_poslednu_ziadost()

        self.assertEqual(
            odpoved.identifikator_ziadosti,
            ziadost.identifikator,
        )
        self.assertEqual(
            rozhranie.zobraz_odpoved(),
            "Odpoveď simulovanej P1",
        )
        self.assertEqual(
            rozhranie.stav,
            StavRozhrania.DOKONCENE,
        )

    def test_cely_tok_s_neuspesnou_odpovedou(self):
        def simulovana_p1(data):
            return {
                "identifikator_ziadosti": data["identifikator"],
                "verzia_protokolu": "1.0",
                "obsah": "Požiadavku sa nepodarilo spracovať.",
                "uspesna": False,
                "kod_chyby": "SPRACOVANIE_ZLYHALO",
            }

        rozhranie = RozhraniePouzivatela(prenos=simulovana_p1)
        rozhranie.prijmi_text("Test")

        odpoved = rozhranie.odosli_poslednu_ziadost()

        self.assertFalse(odpoved.uspesna)
        self.assertEqual(
            rozhranie.stav,
            StavRozhrania.CHYBA,
        )

    def test_odmietnutie_odoslania_bez_p1(self):
        rozhranie = RozhraniePouzivatela()
        rozhranie.prijmi_text("Test")

        with self.assertRaises(KomunikaciaNedostupna):
            rozhranie.odosli_poslednu_ziadost()

    def test_spracovanie_json_odpovede(self):
        ziadost = TvorcaZiadosti().vytvor_textovu_ziadost(
            "relacia-1",
            "Test",
        )

        spracovatel = SpracovatelOdpovedi()

        odpoved = spracovatel.spracuj(
            json.dumps({
                "identifikator_ziadosti": ziadost.identifikator,
                "verzia_protokolu": "1.0",
                "obsah": "Výsledok",
                "uspesna": True,
                "kod_chyby": None,
            }),
            ziadost.identifikator,
        )

        self.assertIsInstance(odpoved, OdpovedEla)
        self.assertEqual(odpoved.obsah, "Výsledok")

    def test_formatovanie_vystupu(self):
        odpoved = OdpovedEla(
            identifikator_ziadosti="ziadost-1",
            cas_vytvorenia="2026-11-01T07:00:00+00:00",
            obsah="Výstup",
            uspesna=True,
        )

        formatovac = FormatovacVystupu()

        self.assertEqual(
            formatovac.zobrazitelny_text(odpoved),
            "Výstup",
        )
        self.assertEqual(
            formatovac.ako_slovnik(odpoved)["obsah"],
            "Výstup",
        )

    def test_sprava_relacie(self):
        relacia = SpravcaRelacie("relacia-1")

        self.assertEqual(
            relacia.stav,
            StavRozhrania.PRIPRAVENE,
        )

        relacia.ukonci()

        with self.assertRaises(RelaciaUkoncena):
            relacia.over_aktivitu()

    def test_neplatna_odpoved(self):
        spracovatel = SpracovatelOdpovedi()

        with self.assertRaises(NeplatnaOdpoved):
            spracovatel.spracuj(
                "{neplatny-json",
                "ziadost-1",
            )

    def test_relacia_po_ukonceni_neprijme_dalsi_vstup(self):
        rozhranie = RozhraniePouzivatela()
        rozhranie.ukonci_relaciu()

        with self.assertRaises(RelaciaUkoncena):
            rozhranie.prijmi_text("Nová požiadavka")


if __name__ == "__main__":
    unittest.main()
