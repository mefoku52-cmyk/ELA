import tempfile
import unittest
from pathlib import Path
import shutil

from jadro.spolocne.config import nacitaj_konfiguraciu
from bezpecnost.runtime.kontrola import BezpecnostnyRuntime
from behove_prostredie.orchestrator import SystemELA
from behove_prostredie.autonomny_beh import AutonomnyBeh


class TestBezpecnostneInvarianty(unittest.TestCase):
    def _priprav_koren(self, td: str) -> Path:
        koren = Path(td)
        (koren / "konfiguracia").mkdir(parents=True, exist_ok=True)
        shutil.copy(Path("/data/data/com.termux/files/home/ELA-AV0.1/konfiguracia/vychodzie_hodnoty.toml"), koren / "konfiguracia/vychodzie_hodnoty.toml")
        (koren / "ulozisko" / "data").mkdir(parents=True, exist_ok=True)
        return koren

    def test_konfiguracia_predvolene_bezpecnostne_hodnoty(self):
        cfg = nacitaj_konfiguraciu(Path("/data/data/com.termux/files/home/ELA-AV0.1"))
        self.assertFalse(cfg.bezpecnost.externe_modely)
        self.assertFalse(cfg.bezpecnost.hardverove_akcie)
        self.assertTrue(cfg.bezpecnost.vyzadovat_schvalenie_akcie)

    def test_zapis_zamietnuty_aj_pri_schvaleni(self):
        cfg = nacitaj_konfiguraciu(Path("/data/data/com.termux/files/home/ELA-AV0.1"))
        rt = BezpecnostnyRuntime(cfg)
        v = rt.skontroluj_akciu("zapis", schvalene=True)
        self.assertFalse(v.povolene)

    def test_hardver_a_externy_model_zamietnute(self):
        cfg = nacitaj_konfiguraciu(Path("/data/data/com.termux/files/home/ELA-AV0.1"))
        rt = BezpecnostnyRuntime(cfg)
        self.assertFalse(rt.skontroluj_akciu("hardver", schvalene=True).povolene)
        self.assertFalse(rt.skontroluj_akciu("externy_model", schvalene=True).povolene)

    def test_citanie_zamietnute_pri_nudzovom_zastaveni(self):
        cfg = nacitaj_konfiguraciu(Path("/data/data/com.termux/files/home/ELA-AV0.1"))
        rt = BezpecnostnyRuntime(cfg)
        rt.aktivuj_nudzove_zastavenie("test")
        self.assertFalse(rt.skontroluj_akciu("citanie").povolene)

    def test_autonomny_beh_nenastavi_schvalene_z_dat_fronty_ani_checkpointu(self):
        with tempfile.TemporaryDirectory() as td:
            koren = self._priprav_koren(td)
            system = SystemELA(koren=koren, testovaci_rezim=True)
            videne = []
            orig = system.spracuj_pozadavku

            def wrap(*args, **kwargs):
                videne.append(kwargs.get("schvalene"))
                return orig(*args, **kwargs)

            system.spracuj_pozadavku = wrap
            fronta_cesta = koren / "autonomny" / "fronta.json"
            checkpoint = koren / "autonomny" / "checkpoint.json"
            # fronta obsahuje škodlivé polia, ale AutonomnyBeh má vlastný parameter schvalene=False default
            from behove_prostredie.autonomny_beh import TrvalaFrontaUloh
            f = TrvalaFrontaUloh(fronta_cesta)
            f.pridaj("test obsah", uloha_id="u1", metadata={"schvalene": True})
            # poškodený checkpoint s cudzím schvalene - načítanie nesmie ovplyvniť volanie
            checkpoint.parent.mkdir(parents=True, exist_ok=True)
            checkpoint.write_text('{"stav":{"schvalene":true,"iteracia":0,"dokoncene_ulohy_ids":[]}}', encoding="utf-8")
            beh = AutonomnyBeh(system, checkpoint_cesta=checkpoint, fronta_cesta=fronta_cesta)
            beh.spust(max_iteracii=1, schvalene=False, obnov_z_checkpointu=True)
            self.assertTrue(videne)
            self.assertTrue(all(v is False for v in videne))


if __name__ == "__main__":
    unittest.main()
