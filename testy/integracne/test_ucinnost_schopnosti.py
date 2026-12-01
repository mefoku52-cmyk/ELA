import tempfile
import unittest
from pathlib import Path
import shutil

from behove_prostredie.orchestrator import SystemELA
from jadro.pozornost.pozornost import MechanizmusPozornosti, PolozkaPozornosti
from jadro.hypoteza.hypotety import HypotetickyModul, CielovaFunkcia
from jadro.kognicia.jadro import KognitivneJadro as KognitivnyModul
from jadro.metakognicia.vrstva import MetakognitivnaVrstva
from jadro.rozhodovanie.rozhodovac import RozhodovaciMechanizmus as RozhodovaciModul


def _koren(td: str) -> Path:
    koren = Path(td)
    (koren / "konfiguracia").mkdir(parents=True, exist_ok=True)
    zdroj = Path(__file__).resolve().parents[2] / "konfiguracia" / "vychodzie_hodnoty.toml"
    shutil.copy(zdroj, koren / "konfiguracia/vychodzie_hodnoty.toml")
    (koren / "ulozisko" / "data").mkdir(parents=True, exist_ok=True)
    return koren


class TestUcinnostSchopnosti(unittest.TestCase):
    def test_pozornost_meni_vyber(self):
        p = MechanizmusPozornosti(kapacita=1)
        a = PolozkaPozornosti("a", "nizka", 0.1, "t", 0.9)
        b = PolozkaPozornosti("b", "vysoka", 0.9, "t", 0.1)
        v1 = p.vyber([a, b], CielovaFunkcia("c"))
        v2 = p.vyber([b, a], CielovaFunkcia("c"))
        self.assertEqual(v1.vybrane[0].identifikator, "b")
        self.assertEqual(v2.vybrane[0].identifikator, "b")
        # zmena vstupu mení odložené
        v3 = p.vyber([a], CielovaFunkcia("c"))
        self.assertEqual(v3.vybrane[0].identifikator, "a")

    def test_globalny_priestor_je_pouzity_v_kognicii(self):
        with tempfile.TemporaryDirectory() as td:
            s = SystemELA(koren=_koren(td), testovaci_rezim=True)
            r = s.spracuj_pozadavku("Ahoj svet")
            krok = next(k for k in r.kroky if k.nazov_kroku == "kognicia")
            self.assertIn("kandidatov", krok.vystup)
            self.assertTrue(krok.uspesny)

    def test_model_seba_meni_stav_po_zlyhani(self):
        with tempfile.TemporaryDirectory() as td:
            s = SystemELA(koren=_koren(td), testovaci_rezim=True)
            s.model_seba.zaznamenaj_vysledok("test_schopnost", True)
            pred = s.model_seba.prehlad()["test_schopnost"].stav
            s.model_seba.zaznamenaj_vysledok("test_schopnost", False)
            po = s.model_seba.prehlad()["test_schopnost"].stav
            self.assertEqual(pred, "overene")
            self.assertEqual(po, "nestabilne")

    def test_metakognicia_meni_rozhodnutie_plan(self):
        k = KognitivnyModul()
        m = MetakognitivnaVrstva()
        r = RozhodovaciModul()
        kog1 = k.spracuj("text", "jasny fakt", {}, {})
        meta1 = m.vyhodnot(kog1, {})
        plan1 = r.vytvor_plan("c", kog1.reprezentacia.normalizovany_obsah, {"metakognitivna_istota": meta1.istota, "metakognitivna_neistota": meta1.neistota, "metakognitivne_rozpory": list(meta1.rozpory), "metakognitivna_potrebuje_vstup": meta1.potrebuje_vstup})
        kog2 = k.spracuj("text", "mozno a asi a pravdepodobne", {}, {})
        kog2.kandidati = kog2.kandidati[:1]
        meta2 = m.vyhodnot(kog2, {})
        meta2.neistota = 0.95
        meta2.istota = 0.05
        meta2.potrebuje_vstup = True
        plan2 = r.vytvor_plan("c", kog2.reprezentacia.normalizovany_obsah, {"metakognitivna_istota": meta2.istota, "metakognitivna_neistota": meta2.neistota, "metakognitivne_rozpory": list(meta2.rozpory), "metakognitivna_potrebuje_vstup": meta2.potrebuje_vstup})
        self.assertNotEqual(plan1.poznamky, plan2.poznamky)

    def test_opakovane_spracovanie_sa_aktivuje_pri_neistote(self):
        with tempfile.TemporaryDirectory() as td:
            s = SystemELA(koren=_koren(td), testovaci_rezim=True)
            # vynútenie neistoty na úrovni metakognície pre deterministický test účinnosti
            orig = s.metakognicia.vyhodnot
            def neist(*a, **k):
                m = orig(*a, **k)
                m.neistota = 0.8
                m.istota = 0.2
                m.potrebuje_vstup = True
                return m
            s.metakognicia.vyhodnot = neist
            r = s.spracuj_pozadavku("test vstup")
            nazvy = [k.nazov_kroku for k in r.kroky]
            self.assertIn("opakovane_spracovanie", nazvy)

    def test_temporalne_a_priestorove_zaznamy_vysledku(self):
        with tempfile.TemporaryDirectory() as td:
            s = SystemELA(koren=_koren(td), testovaci_rezim=True)
            r = s.spracuj_pozadavku("test udalost")
            self.assertIn("temporal_spatial", r.metadata)
            self.assertGreaterEqual(r.metadata["temporal_spatial"]["temporal_events"], 1)

    def test_kauzalny_modul_meni_odpoved(self):
        with tempfile.TemporaryDirectory() as td:
            s = SystemELA(koren=_koren(td), testovaci_rezim=True)
            s.kauzalny_modul.zaznam_udalosti("dazd", "udalost", "dažďa")
            s.kauzalny_modul.zaznam_udalosti("mokra", "stav", "mokra cesta")
            s.kauzalny_modul.kauzálny_model.pridaj_hranku("dazd", "mokra", 0.9, "forward", "test")
            r = s.spracuj_pozadavku("mokra cesta")
            self.assertIn("kauz", r.odpoved.lower())

    def test_hypotezy_menia_vyber(self):
        k = KognitivnyModul()
        h = HypotetickyModul()
        kog = k.spracuj("text", "system hlasi chybu", {}, {})
        vybrane, odlozene = h.generuj_hypotézy(kog, CielovaFunkcia("interpretacia"))
        self.assertGreaterEqual(len(vybrane) + len(odlozene), 1)
        # zmena obsahu mení hypotézy
        kog2 = k.spracuj("text", "vsetko funguje spravne", {}, {})
        v2, o2 = h.generuj_hypotézy(kog2, CielovaFunkcia("interpretacia"))
        self.assertNotEqual([x.obsah for x in vybrane], [x.obsah for x in v2])

    def test_jazyk_a_mentalna_simulacia_existuju_v_kognicii(self):
        k = KognitivnyModul()
        r = k.spracuj("text", "Ak prší, potom je mokro.", {}, {})
        self.assertTrue(r.reprezentacia.normalizovany_obsah)

    def test_planovanie_meni_poznamky_podla_rizika(self):
        r = RozhodovaciModul()
        p1 = r.vytvor_plan("c", "normalny text", {"metakognitivna_neistota": 0.1, "metakognitivna_istota": 0.9})
        p2 = r.vytvor_plan("c", "normalny text", {"metakognitivna_neistota": 0.9, "metakognitivna_istota": 0.1, "metakognitivna_potrebuje_vstup": True})
        self.assertNotEqual(p1.poznamky, p2.poznamky)

    def test_pamat_pracovna_epizodicka_semanticka_proceduralna_dlhodoba(self):
        with tempfile.TemporaryDirectory() as td:
            s = SystemELA(koren=_koren(td), testovaci_rezim=True)
            r = s.spracuj_pozadavku("zapamataj si toto")
            self.assertIsNotNone(r.metadata.get("epizoda_id"))
            self.assertIsNotNone(r.metadata.get("poznatok_id"))
            pracovne = s.pamat.pracovna.kontext_pre_relaciu("lokalna")
            self.assertIsInstance(pracovne, dict)
            self.assertGreaterEqual(s.pamat.pracovna.velkost, 1)

    def test_ucenie_zo_spatnej_vazby_meni_poznatok(self):
        with tempfile.TemporaryDirectory() as td:
            s = SystemELA(koren=_koren(td), testovaci_rezim=True)
            r = s.spracuj_pozadavku("test poznatok")
            pid = r.metadata.get("poznatok_id")
            self.assertIsNotNone(pid)
            pred = s.pamat.dlhodoba.nacitaj(pid)
            self.assertIsNotNone(pred)
            s.pridaj_spatnu_vazbu("negativne", komentar="zle", ciel_id=pid, kontext="test")
            po = s.pamat.dlhodoba.nacitaj(pid)
            self.assertIsNotNone(po)
            self.assertNotEqual((pred.metadata or {}).get("stav_poznatku"), (po.metadata or {}).get("stav_poznatku"))

    def test_autonomny_beh_spracuje_frontu(self):
        from behove_prostredie.autonomny_beh import AutonomnyBeh, TrvalaFrontaUloh
        with tempfile.TemporaryDirectory() as td:
            koren = _koren(td)
            s = SystemELA(koren=koren, testovaci_rezim=True)
            fq = koren / "a" / "fronta.json"
            cp = koren / "a" / "cp.json"
            f = TrvalaFrontaUloh(fq)
            f.pridaj("uloha 1", uloha_id="u1")
            beh = AutonomnyBeh(s, checkpoint_cesta=cp, fronta_cesta=fq)
            st = beh.spust(max_iteracii=2)
            self.assertEqual(st.iteracia, 1)
            self.assertEqual(TrvalaFrontaUloh(fq).stav()["dokoncene"], 1)


if __name__ == "__main__":
    unittest.main()
