"""
Integračné testy end-to-end textového toku P0.

Pokrýva celý cyklus: prijatie vstupu → vytvorenie žiadosti →
odoslanie cez prenosovú funkciu → spracovanie odpovede → stav
relácie. Používa výhradne verejné rozhranie RozhraniePouzivatela.
"""
import json
import unittest

from pouzivatelske_rozhranie.chyby import (
    NeplatnyVstup,
    NesuladIdentifikatorov,
)
from pouzivatelske_rozhranie.model_sprav import (
    StavRozhrania,
    TypVstupu,
    VERZIA_PROTOKOLU,
)
from pouzivatelske_rozhranie.rozhranie import RozhraniePouzivatela


def _odpoved_pre(data: dict, obsah: str) -> dict:
    return {
        "identifikator_ziadosti": data["identifikator"],
        "verzia_protokolu": VERZIA_PROTOKOLU,
        "obsah": obsah,
        "uspesna": True,
        "kod_chyby": None,
    }


class TestEndToEndTextovyTok(unittest.TestCase):

    def test_dva_cykly_v_jednej_relacii(self):
        """Relácia zvládne opakované cykly žiadosť–odpoveď za sebou."""
        rozhranie = RozhraniePouzivatela(
            prenos=lambda data: _odpoved_pre(data, f"echo:{data['obsah']}"),
        )

        self.assertEqual(rozhranie.stav, StavRozhrania.PRIPRAVENE)

        prva = rozhranie.prijmi_text("Prvá správa")
        self.assertEqual(rozhranie.stav, StavRozhrania.CAKA_NA_ODPOVED)
        prva_odpoved = rozhranie.odosli_poslednu_ziadost()
        self.assertEqual(rozhranie.stav, StavRozhrania.DOKONCENE)
        self.assertEqual(prva_odpoved.obsah, "echo:Prvá správa")

        druha = rozhranie.prijmi_text("Druhá správa")
        self.assertNotEqual(prva.identifikator, druha.identifikator)
        self.assertEqual(rozhranie.posledna_ziadost.identifikator,
                         druha.identifikator)
        self.assertIsNone(rozhranie.posledna_odpoved)

        rozhranie.odosli_poslednu_ziadost()
        self.assertEqual(rozhranie.zobraz_odpoved(), "echo:Druhá správa")
        self.assertEqual(rozhranie.stav, StavRozhrania.DOKONCENE)

    def test_prenos_dostane_kompletny_payload_ziadosti(self):
        """Prenosová funkcia dostane slovník so všetkými poľami protokolu."""
        prijate = []

        def prenos(data):
            prijate.append(data)
            return _odpoved_pre(data, "OK")

        rozhranie = RozhraniePouzivatela(
            identifikator_relacie="relacia-e2e",
            prenos=prenos,
        )
        ziadost = rozhranie.prijmi_text("  Kontrola payloadu  ")
        rozhranie.odosli_poslednu_ziadost()

        self.assertEqual(len(prijate), 1)
        data = prijate[0]
        self.assertEqual(data["identifikator"], ziadost.identifikator)
        self.assertEqual(data["identifikator_relacie"], "relacia-e2e")
        self.assertEqual(data["typ_vstupu"], TypVstupu.TEXT.value)
        self.assertEqual(data["obsah"], "Kontrola payloadu")
        self.assertEqual(data["verzia_protokolu"], VERZIA_PROTOKOLU)
        self.assertIsNone(data["media"])

    def test_prenos_vrati_json_retazec(self):
        """Tok funguje aj keď prenos vráti JSON reťazec namiesto slovníka."""
        rozhranie = RozhraniePouzivatela(
            prenos=lambda data: json.dumps(
                _odpoved_pre(data, "Odpoveď ako JSON"),
                ensure_ascii=False,
            ),
        )

        rozhranie.prijmi_text("Test JSON cesty")
        odpoved = rozhranie.odosli_poslednu_ziadost()

        self.assertTrue(odpoved.uspesna)
        self.assertEqual(rozhranie.zobraz_odpoved(), "Odpoveď ako JSON")
        self.assertEqual(rozhranie.stav, StavRozhrania.DOKONCENE)

    def test_nesulad_identifikatora_nezmeni_stav_relacie(self):
        """Odpoveď patriaca inej žiadosti zlyhá a relácia čaká ďalej."""
        def prenos(data):
            odpoved = _odpoved_pre(data, "Cudzia odpoveď")
            odpoved["identifikator_ziadosti"] = "iny-identifikator"
            return odpoved

        rozhranie = RozhraniePouzivatela(prenos=prenos)
        rozhranie.prijmi_text("Test nesúladu")

        with self.assertRaises(NesuladIdentifikatorov):
            rozhranie.odosli_poslednu_ziadost()

        self.assertEqual(rozhranie.stav, StavRozhrania.CAKA_NA_ODPOVED)
        self.assertIsNone(rozhranie.posledna_odpoved)

    def test_neplatny_vstup_nevytvori_ziadost(self):
        """Prázdny vstup zlyhá už pri prijatí a relácia ostane pripravená."""
        rozhranie = RozhraniePouzivatela(
            prenos=lambda data: _odpoved_pre(data, "OK"),
        )

        with self.assertRaises(NeplatnyVstup):
            rozhranie.prijmi_text("   ")

        self.assertEqual(rozhranie.stav, StavRozhrania.PRIPRAVENE)
        self.assertIsNone(rozhranie.posledna_ziadost)

    def test_stav_relacie_odraza_tok(self):
        """ziskaj_stav vracia konzistentné údaje počas celého toku."""
        rozhranie = RozhraniePouzivatela(
            identifikator_relacie="relacia-stav",
            prenos=lambda data: _odpoved_pre(data, "OK"),
        )

        stav0 = rozhranie.ziskaj_stav()
        self.assertEqual(stav0["identifikator_relacie"], "relacia-stav")
        self.assertEqual(stav0["stav"], StavRozhrania.PRIPRAVENE.value)
        self.assertIsNone(stav0["posledna_ziadost"])

        ziadost = rozhranie.prijmi_text("Sledovanie stavu")
        stav1 = rozhranie.ziskaj_stav()
        self.assertEqual(stav1["stav"], StavRozhrania.CAKA_NA_ODPOVED.value)
        self.assertEqual(stav1["posledna_ziadost"], ziadost.identifikator)

        rozhranie.odosli_poslednu_ziadost()
        stav2 = rozhranie.ziskaj_stav()
        self.assertEqual(stav2["stav"], StavRozhrania.DOKONCENE.value)
        self.assertEqual(stav2["posledna_ziadost"], ziadost.identifikator)


if __name__ == "__main__":
    unittest.main()
