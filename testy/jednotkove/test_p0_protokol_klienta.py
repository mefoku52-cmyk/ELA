import unittest

from rozhrania.protokol_klienta import (
    KodChybyKlienta,
    SpecifikaciaKlienta,
    SpravcaSpojenia,
    StavSpojenia,
)


class TestSpecifikaciaKlienta(unittest.TestCase):

    def test_predvolene_hodnoty(self):
        spec = SpecifikaciaKlienta()
        self.assertEqual(spec.podporovana_verzia_protokolu, "1.0")
        self.assertIn("text", spec.podporovane_typy_vstupu)
        self.assertIn("audio", spec.podporovane_typy_vstupu)
        self.assertIn("image", spec.podporovane_typy_vstupu)
        self.assertTrue(spec.vyzaduje_identifikaciu_relacie)
        self.assertTrue(spec.vyzaduje_verziu_protokolu)
        self.assertTrue(spec.vyaduje_schvalovanie_akcii)
        self.assertFalse(spec.externe_modely_povolene)
        self.assertFalse(spec.hardverove_akcie_povolene)

    def test_kompatibilna_verzia(self):
        spec = SpecifikaciaKlienta()
        self.assertTrue(spec.je_kompatibilna_verzia("1.0"))
        self.assertFalse(spec.je_kompatibilna_verzia("2.0"))

    def test_podporovany_typ(self):
        spec = SpecifikaciaKlienta()
        self.assertTrue(spec.je_podporovany_typ("text"))
        self.assertTrue(spec.je_podporovany_typ("audio"))
        self.assertTrue(spec.je_podporovany_typ("image"))
        self.assertFalse(spec.je_podporovany_typ("video"))


class TestSpravcaSpojenia(unittest.TestCase):

    def setUp(self):
        self.spravca = SpravcaSpojenia()

    def test_pociatocny_stav(self):
        self.assertEqual(self.spravca.stav, StavSpojenia.ODPOJENE)
        self.assertFalse(self.spravca.je_pripojene)

    def test_pripojenie(self):
        self.spravca.zacni_pripojanie()
        self.assertEqual(self.spravca.stav, StavSpojenia.PRIPOJUJE)

        self.spravca.potvrd_pripojenie()
        self.assertEqual(self.spravca.stav, StavSpojenia.PRIPOJENE)
        self.assertTrue(self.spravca.je_pripojene)

    def test_odpojenie(self):
        self.spravca.zacni_pripojanie()
        self.spravca.potvrd_pripojenie()
        self.spravca.zacni_odpojenie()
        self.assertEqual(self.spravca.stav, StavSpojenia.ODPOJUJE)

        self.spravca.potvrd_odpojenie()
        self.assertEqual(self.spravca.stav, StavSpojenia.ODPOJENE)
        self.assertFalse(self.spravca.je_pripojene)

    def test_pripojenie_z_pripojeneho_stavu(self):
        self.spravca.zacni_pripojanie()
        self.spravca.potvrd_pripojenie()
        with self.assertRaises(RuntimeError):
            self.spravca.zacni_pripojanie()

    def test_potvrd_pripojenie_bez_zaciatku(self):
        with self.assertRaises(RuntimeError):
            self.spravca.potvrd_pripojenie()

    def test_odpojenie_z_odpojeneho_stavu(self):
        with self.assertRaises(RuntimeError):
            self.spravca.zacni_odpojenie()

    def test_potvrd_odpojenie_bez_zaciatku(self):
        with self.assertRaises(RuntimeError):
            self.spravca.potvrd_odpojenie()

    def test_chyba_spojenia(self):
        self.spravca.zacni_pripojanie()
        self.spravca.potvrd_pripojenie()
        self.spravca.nahlas_chybu_spojenia()
        self.assertEqual(self.spravca.stav, StavSpojenia.CHYBA_SPOJENIA)

    def test_odpojenie_z_chyby_spojenia(self):
        self.spravca.zacni_pripojanie()
        self.spravca.potvrd_pripojenie()
        self.spravca.nahlas_chybu_spojenia()
        self.spravca.zacni_odpojenie()
        self.spravca.potvrd_odpojenie()
        self.assertEqual(self.spravca.stav, StavSpojenia.ODPOJENE)

    def test_over_kompatibilitu_klienta_platne(self):
        vysledok = self.spravca.over_kompatibilitu_klienta(
            "1.0", ["text", "audio", "image"]
        )
        self.assertTrue(vysledok)

    def test_over_kompatibilitu_klienta_neplatna_verzia(self):
        vysledok = self.spravca.over_kompatibilitu_klienta(
            "2.0", ["text"]
        )
        self.assertFalse(vysledok)

    def test_over_kompatibilitu_klienta_neplatny_typ(self):
        vysledok = self.spravca.over_kompatibilitu_klienta(
            "1.0", ["text", "video"]
        )
        self.assertFalse(vysledok)

    def test_over_kompatibilitu_klienta_podmnozina_typov(self):
        vysledok = self.spravca.over_kompatibilitu_klienta(
            "1.0", ["text"]
        )
        self.assertTrue(vysledok)


class TestKodyChieb(unittest.TestCase):

    def test_kody_chyb_su_textove(self):
        for kod in KodChybyKlienta:
            self.assertIsInstance(kod.value, str)

    def test_kody_su_unikatne(self):
        hodnoty = [kod.value for kod in KodChybyKlienta]
        self.assertEqual(len(hodnoty), len(set(hodnoty)))

    def test_dolezite_kody_existuju(self):
        self.assertEqual(
            KodChybyKlienta.NEPLATNY_VSTUP.value, "NEPLATNY_VSTUP"
        )
        self.assertEqual(
            KodChybyKlienta.KOMUNIKACIA_NEDOSTUPNA.value,
            "KOMUNIKACIA_NEDOSTUPNA",
        )
        self.assertEqual(
            KodChybyKlienta.PREKROCENY_CASOVY_LIMIT.value,
            "PREKROCENY_CASOVY_LIMIT",
        )
        self.assertEqual(
            KodChybyKlienta.ODPOJENIE_SPOJENIA.value,
            "ODPOJENIE_SPOJENIA",
        )
        self.assertEqual(
            KodChybyKlienta.NEPLATNE_MEDIA.value,
            "NEPLATNE_MEDIA",
        )


if __name__ == "__main__":
    unittest.main()
