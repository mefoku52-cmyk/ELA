import json
import os
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from pamat.rozhranie.modely import ZaznamPamate, TypPamate
from pamat.sprava.spravca import SpravcaPamate
from ulozisko.repozitare.suborove import SuboroveUlozisko, DlhodobaPamatRepo, ChybaUloziskaPamate


def _zaznam(id_s: str, obsah: str, typ: str = "semanticka", meta=None, povod="test", doh=0.5) -> ZaznamPamate:
    return ZaznamPamate(
        identifikator=id_s,
        typ=typ,
        obsah=obsah,
        metadata=dict(meta or {}),
        povod=povod,
        doveryhodnost=doh,
    )


class TestPamatPerzistencia(unittest.TestCase):
    def test_80_subbeznych_zapisov_bez_straty(self):
        with tempfile.TemporaryDirectory() as td:
            cesta = Path(td) / "ulozisko" / "data" / "dlhodoba_pamat.json"
            repo = DlhodobaPamatRepo(cesta)
            errors = []

            def worker(i: int) -> None:
                try:
                    repo.uloz(_zaznam(f"k{i}", f"obsah-{i}"))
                except Exception as e:
                    errors.append(e)

            threads = [threading.Thread(target=worker, args=(i,)) for i in range(80)]
            for t in threads:
                t.start()
            for t in threads:
                t.join()

            self.assertEqual(errors, [])
            self.assertEqual(len(repo.vyhladaj("", limit=200).zaznamy), 80)
            # opätovné načítanie z disku
            repo2 = DlhodobaPamatRepo(cesta)
            self.assertEqual(len(repo2.vyhladaj("", limit=200).zaznamy), 80)

    def test_subbezne_zapisy_viac_instancii_repository(self):
        with tempfile.TemporaryDirectory() as td:
            cesta = Path(td) / "pam.json"
            errors = []

            def worker(i: int) -> None:
                try:
                    repo = DlhodobaPamatRepo(cesta)
                    repo.uloz(_zaznam(f"m{i}", f"multi-{i}"))
                except Exception as e:
                    errors.append(e)

            threads = [threading.Thread(target=worker, args=(i,)) for i in range(60)]
            for t in threads:
                t.start()
            for t in threads:
                t.join()

            self.assertEqual(errors, [])
            repo = DlhodobaPamatRepo(cesta)
            self.assertEqual(len(repo.vyhladaj("", limit=200).zaznamy), 60)

    def test_poskodeny_json_vyvola_chybu_a_ponecha_subor(self):
        with tempfile.TemporaryDirectory() as td:
            cesta = Path(td) / "pam.json"
            cesta.write_text("{poskodene", encoding="utf-8")
            with self.assertRaises(ChybaUloziskaPamate):
                DlhodobaPamatRepo(cesta).vyhladaj("", limit=10)
            self.assertEqual(cesta.read_text(encoding="utf-8"), "{poskodene")

    def test_obnova_zo_zalohy_pri_poskodenom_hlavnom(self):
        with tempfile.TemporaryDirectory() as td:
            cesta = Path(td) / "pam.json"
            repo = DlhodobaPamatRepo(cesta)
            repo.uloz(_zaznam("a1", "zachovat", doh=0.9))
            # vytvor platnú zálohu explicitne konzistentným stavom
            zal = cesta.with_suffix(".json.bak")
            self.assertTrue(zal.exists())
            povodne = json.loads(cesta.read_text(encoding="utf-8"))
            self.assertIn("a1", povodne["zaznamy"])
            # poškodenie hlavného súboru
            cesta.write_text("{rozbite", encoding="utf-8")
            repo2 = DlhodobaPamatRepo(cesta)
            vys = repo2.vyhladaj("zachovat", limit=10)
            self.assertEqual(vys.pocet, 1)
            self.assertEqual(vys.zaznamy[0].identifikator, "a1")
            # hlavný súbor obnovený na platný JSON
            opravene = json.loads(cesta.read_text(encoding="utf-8"))
            self.assertIn("a1", opravene["zaznamy"])

    def test_bezpecne_zlyhanie_ak_poskodena_aj_zaloha(self):
        with tempfile.TemporaryDirectory() as td:
            cesta = Path(td) / "pam.json"
            cesta.write_text("{rozbite", encoding="utf-8")
            cesta.with_suffix(".json.bak").write_text("{tiez", encoding="utf-8")
            with self.assertRaises(ChybaUloziskaPamate):
                DlhodobaPamatRepo(cesta).nacitaj("x")
            # nič neprepísané na prázdnu platnú DB
            self.assertEqual(cesta.read_text(encoding="utf-8"), "{rozbite")

    def test_zlyhanie_zapisu_neposkodi_existujuce_data(self):
        with tempfile.TemporaryDirectory() as td:
            cesta = Path(td) / "pam.json"
            repo = DlhodobaPamatRepo(cesta)
            repo.uloz(_zaznam("keep", "povodne"))
            pred = cesta.read_text(encoding="utf-8")
            with patch("ulozisko.repozitare.suborove.os.replace", side_effect=OSError("disk")):
                with self.assertRaises(OSError):
                    repo.uloz(_zaznam("new", "nove"))
            po = cesta.read_text(encoding="utf-8")
            self.assertEqual(pred, po)
            repo2 = DlhodobaPamatRepo(cesta)
            self.assertIsNotNone(repo2.nacitaj("keep"))
            self.assertIsNone(repo2.nacitaj("new"))

    def test_zachovanie_existujucich_dat_a_opatovne_nacitanie(self):
        with tempfile.TemporaryDirectory() as td:
            cesta = Path(td) / "pam.json"
            repo = DlhodobaPamatRepo(cesta)
            repo.uloz(_zaznam("a", "jedna"))
            repo.uloz(_zaznam("b", "dva"))
            repo2 = DlhodobaPamatRepo(cesta)
            self.assertIsNotNone(repo2.nacitaj("a"))
            self.assertIsNotNone(repo2.nacitaj("b"))
            self.assertEqual(repo2.vyhladaj("", limit=10).pocet, 2)

    def test_subbezne_citanie_a_zapis(self):
        with tempfile.TemporaryDirectory() as td:
            cesta = Path(td) / "pam.json"
            repo = DlhodobaPamatRepo(cesta)
            repo.uloz(_zaznam("seed", "seed"))
            errors = []

            def writer(i: int) -> None:
                try:
                    DlhodobaPamatRepo(cesta).uloz(_zaznam(f"w{i}", f"val{i}"))
                except Exception as e:
                    errors.append(e)

            def reader() -> None:
                try:
                    for _ in range(30):
                        DlhodobaPamatRepo(cesta).vyhladaj("", limit=200)
                except Exception as e:
                    errors.append(e)

            threads = [threading.Thread(target=writer, args=(i,)) for i in range(30)]
            threads += [threading.Thread(target=reader) for _ in range(10)]
            for t in threads:
                t.start()
            for t in threads:
                t.join()
            self.assertEqual(errors, [])
            self.assertEqual(DlhodobaPamatRepo(cesta).vyhladaj("", limit=200).pocet, 31)

    def test_uvolnenie_zamku_po_vynimke(self):
        with tempfile.TemporaryDirectory() as td:
            cesta = Path(td) / "pam.json"
            repo = DlhodobaPamatRepo(cesta)
            repo.uloz(_zaznam("a", "aa"))
            ulo = repo._ulozisko

            def mutuj_chybne(data):
                data["zaznamy"]["bad"] = {"identifikator": "bad"}
                raise RuntimeError("boom")

            with self.assertRaises(RuntimeError):
                ulo.uprav_atomicky(mutuj_chybne)
            # zámok nesmie zostať držaný - ďalšia operácia musí prebehnúť
            repo.uloz(_zaznam("b", "bb"))
            self.assertIsNotNone(repo.nacitaj("b"))

    def test_izolacia_testovacieho_uloziska(self):
        with tempfile.TemporaryDirectory() as td:
            koren = Path(td)
            prod = SpravcaPamate(koren, testovaci_rezim=False, dlhodoba_pamat_povolena=True)
            test = SpravcaPamate(koren, testovaci_rezim=True)
            prod.uloz_dlhodobo(TypPamate.SEMANTICKA.value, "prod-data", {}, "t", 0.8)
            test.uloz_dlhodobo(TypPamate.SEMANTICKA.value, "test-data", {}, "t", 0.8)
            self.assertTrue((koren / "ulozisko" / "data" / "dlhodoba_pamat.json").exists())
            self.assertTrue((koren / "ulozisko" / "data" / "dlhodoba_pamat_test.json").exists())
            self.assertEqual(len(prod.vyhladaj_dlhodobo("prod-data", 10)), 1)
            self.assertEqual(len(prod.vyhladaj_dlhodobo("test-data", 10)), 0)
            self.assertEqual(len(test.vyhladaj_dlhodobo("test-data", 10)), 1)
            self.assertEqual(len(test.vyhladaj_dlhodobo("prod-data", 10)), 0)

    def test_deduplikacia_a_aktualizacia_zachovane(self):
        with tempfile.TemporaryDirectory() as td:
            cesta = Path(td) / "pam.json"
            repo = DlhodobaPamatRepo(cesta)
            z = repo.uloz(_zaznam("id1", "fakt", "semanticka", doh=0.4, povod="p1"))
            z2 = repo.uloz(_zaznam("id2", "fakt", "semanticka", doh=0.9, povod="p2"))
            self.assertEqual(z.identifikator, z2.identifikator)
            nac = repo.nacitaj(z.identifikator)
            self.assertIsNotNone(nac)
            self.assertAlmostEqual(nac.doveryhodnost, 0.9)
            # aktualizácia
            upd = repo.aktualizuj(z.identifikator, obsah="novy fakt", metadata={"x": 1})
            self.assertIsNotNone(upd)
            self.assertEqual(upd.obsah, "novy fakt")
            self.assertEqual(upd.metadata.get("x"), 1)
            # deaktivácia
            self.assertTrue(repo.deaktivuj(z.identifikator, "dovod"))
            nac2 = repo.nacitaj(z.identifikator)
            self.assertFalse(nac2.aktivny)
            self.assertEqual(nac2.metadata.get("dovod_deaktivacie"), "dovod")
            self.assertEqual(repo.vyhladaj("novy fakt", limit=10).pocet, 0)


if __name__ == "__main__":
    unittest.main()
