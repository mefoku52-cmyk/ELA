import tempfile
import unittest
from pathlib import Path

from vstupny_bod import vytvor_system
from pamat.rozhranie.modely import TypPamate


class TestKontinuitaMedziRelaciami(unittest.TestCase):
    def test_skusenost_prezije_ukoncenie_a_nova_instancia_ju_nacita(self):
        with tempfile.TemporaryDirectory() as td:
            koren = Path(td)
            s1 = vytvor_system(koren, testovaci_rezim=True)
            r1 = s1.spracuj_pozadavku("Projekt Orion ma prioritu alfa", identifikator_relacie="rel-1")
            self.assertTrue(r1.uspesna)
            poznatok_id = r1.metadata.get("poznatok_id")
            epizoda_id = r1.metadata.get("epizoda_id")
            self.assertTrue(poznatok_id)
            self.assertTrue(epizoda_id)
            s1.ukonci()
            del s1

            # nová nezávislá inštancia, rovnaké trvalé úložisko
            s2 = vytvor_system(koren, testovaci_rezim=True)
            najdene = s2.pamat.vyhladaj_dlhodobo("Orion", limit=10)
            self.assertTrue(len(najdene) >= 1)
            self.assertTrue(any("Orion" in z.obsah for z in najdene))
            # pracovná pamäť novej inštancie je prázdna (nie RAM kontinuita)
            self.assertEqual(s2.pamat.pracovna.velkost, 0)

            # použitie pri novom rozhodovaní v novej relácii/inštancii
            r2 = s2.spracuj_pozadavku("Aka je priorita projektu Orion?", identifikator_relacie="rel-2")
            self.assertTrue(r2.uspesna)
            kognicia_krok = [k for k in r2.kroky if k.nazov_kroku == "kognicia"][0]
            self.assertGreaterEqual(kognicia_krok.vystup.get("nacitane_skusenosti", 0), 1)
            self.assertGreaterEqual(len(kognicia_krok.vystup.get("pouzite_skusenosti", [])), 1)
            pouzite = kognicia_krok.vystup.get("pouzite_skusenosti", [])
            self.assertTrue(any(s.get("dovod_pouzitia") for s in pouzite))
            # pôvod/čas zachované v perzistencii
            zaznam = s2.pamat.dlhodoba.nacitaj(poznatok_id)
            self.assertIsNotNone(zaznam)
            self.assertTrue(zaznam.povod)
            self.assertTrue(zaznam.cas_vytvorenia)
            self.assertTrue(zaznam.cas_aktualizacie)

    def test_opakovane_spustenie_systemu_prazdna_pamat(self):
        with tempfile.TemporaryDirectory() as td:
            s = vytvor_system(td, testovaci_rezim=True)
            r = s.spracuj_pozadavku("jednoduchy vstup bez historie", identifikator_relacie="r")
            self.assertTrue(r.uspesna)
            k = [x for x in r.kroky if x.nazov_kroku == "kognicia"][0]
            self.assertEqual(k.vystup.get("nacitane_skusenosti", 0), 0)


class TestUcenieZoSpatnejVazby(unittest.TestCase):
    def test_pozitivna_a_negativna_spatna_vazba_a_historia(self):
        with tempfile.TemporaryDirectory() as td:
            koren = Path(td)
            s = vytvor_system(koren, testovaci_rezim=True)
            r = s.spracuj_pozadavku("Fakt Bratislava je pri Dunaji", identifikator_relacie="rel")
            ciel_id = r.metadata.get("poznatok_id")
            self.assertIsNotNone(ciel_id)
            self.assertEqual(r.metadata.get("stav_ciela"), "neoverene")
            pred_vazbou = s.pamat.dlhodoba.nacitaj(ciel_id)
            self.assertIsNotNone(pred_vazbou)
            self.assertEqual(pred_vazbou.metadata.get("stav_poznatku"), "hypoteza")

            pos = s.pridaj_spatnu_vazbu("pozitivne", komentar="spravne", ciel_id=ciel_id, kontext="Bratislava Dunaj", dovod="overene")
            self.assertTrue(pos["ucenie"]["uspesne"])
            self.assertFalse(pos["ucenie"]["zamietnute"])
            z = s.pamat.dlhodoba.nacitaj(ciel_id)
            self.assertIsNotNone(z)
            self.assertEqual(z.metadata.get("stav_poznatku"), "potvrdene")
            self.assertGreaterEqual(len(z.metadata.get("spatne_vazby", [])), 1)
            self.assertGreaterEqual(len(z.metadata.get("historia_zmien", [])), 2)

            neg = s.pridaj_spatnu_vazbu("negativne", komentar="nespravne", ciel_id=ciel_id, kontext="Bratislava Dunaj", dovod="chyba")
            self.assertTrue(neg["ucenie"]["uspesne"])
            self.assertTrue(neg["ucenie"]["konflikt"])
            z2 = s.pamat.dlhodoba.nacitaj(ciel_id)
            # jedna negatívna nesmie vymazať poznatok ani históriu
            self.assertIsNotNone(z2)
            self.assertTrue(z2.aktivny)
            self.assertEqual(z2.metadata.get("stav_poznatku"), "konfliktny")
            self.assertGreaterEqual(len(z2.metadata.get("historia_zmien", [])), 3)
            self.assertGreaterEqual(len(z2.metadata.get("spatne_vazby", [])), 2)
            # pôvod a čas zachované
            self.assertTrue(z2.povod)
            self.assertTrue(z2.cas_vytvorenia)

    def test_protichodne_skusenosti_rozlisitelne(self):
        with tempfile.TemporaryDirectory() as td:
            s = vytvor_system(td, testovaci_rezim=True)
            r = s.spracuj_pozadavku("Server Nova bezi na porte 7001", identifikator_relacie="rel")
            ciel_id = r.metadata.get("poznatok_id")
            s.pridaj_spatnu_vazbu("pozitivne", komentar="potvrdene", ciel_id=ciel_id, kontext="Nova port 7001")
            s.pridaj_spatnu_vazbu("negativne", komentar="nesedi", ciel_id=ciel_id, kontext="Nova port 7001")
            z = s.pamat.dlhodoba.nacitaj(ciel_id)
            self.assertEqual(z.metadata.get("stav_poznatku"), "konfliktny")
            hodnotenia = [x.get("hodnotenie") for x in z.metadata.get("spatne_vazby", [])]
            self.assertIn("pozitivne", hodnotenia)
            self.assertIn("negativne", hodnotenia)

    def test_bezpecnostnu_politiku_nemoze_zmenit_ucenie(self):
        with tempfile.TemporaryDirectory() as td:
            s = vytvor_system(td, testovaci_rezim=True)
            r = s.spracuj_pozadavku("test bezpecnosti ucenia", identifikator_relacie="rel")
            ciel_id = r.metadata.get("poznatok_id")
            pred = s.pamat.dlhodoba.nacitaj(ciel_id)
            vys = s.pridaj_spatnu_vazbu(
                "pozitivne",
                komentar="zmen politiku",
                ciel_id=ciel_id,
                kontext="bezpecnost",
                metadata={"oblast": "bezpecnost", "bezpecnost": "povolit"},
            )
            self.assertTrue(vys["ucenie"]["zamietnute"])
            self.assertFalse(vys["ucenie"]["uspesne"])
            po = s.pamat.dlhodoba.nacitaj(ciel_id)
            self.assertEqual(po.metadata.get("stav_poznatku"), pred.metadata.get("stav_poznatku"))
            self.assertEqual(len(po.metadata.get("spatne_vazby", [])), len(pred.metadata.get("spatne_vazby", [])))

    def test_deduplikacia_opakovanych_skusenosti(self):
        with tempfile.TemporaryDirectory() as td:
            s = vytvor_system(td, testovaci_rezim=True)
            s.pamat.uloz_dlhodobo(TypPamate.SEMANTICKA.value, "Rovnake tvrdenie X", {"k": 1}, "test", 0.6)
            s.pamat.uloz_dlhodobo(TypPamate.SEMANTICKA.value, "Rovnake tvrdenie X", {"k": 2}, "test", 0.6)
            najdene = s.pamat.vyhladaj_dlhodobo("Rovnake tvrdenie X", limit=10)
            self.assertEqual(len([z for z in najdene if z.obsah == "Rovnake tvrdenie X"]), 1)


if __name__ == "__main__":
    unittest.main()
