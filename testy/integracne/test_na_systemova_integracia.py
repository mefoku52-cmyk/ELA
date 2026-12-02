import tempfile
from pathlib import Path

from behove_prostredie.orchestrator import SystemELA


def _sys(td):
    return SystemELA(Path(td), testovaci_rezim=True)


def test_na1_pracovna_pamat_izolovana_medzi_relaciami():
    with tempfile.TemporaryDirectory() as td:
        s = _sys(td)
        s.spracuj_pozadavku("tajna ALFA", identifikator_relacie="A")
        s.spracuj_pozadavku("verejna BETA", identifikator_relacie="B")
        ctx_a = s.pamat.kontext_pre_spracovanie("tajna", relacia_id="A")
        ctx_b = s.pamat.kontext_pre_spracovanie("tajna", relacia_id="B")
        assert "ALFA" in ctx_a["posledne_temy"]
        assert "ALFA" not in ctx_b["posledne_temy"]
        assert "BETA" in ctx_b["posledne_temy"]
        # kontextový slovník nesmie pretekať
        s.pamat.pracovna.nastav_kontext("k", "v", relacia_id="A")
        assert s.pamat.kontext_pre_spracovanie("", relacia_id="B")["kontext"].get("k") is None
        assert s.pamat.kontext_pre_spracovanie("", relacia_id="A")["kontext"].get("k") == "v"


def test_na2_metakognicia_meni_rozhodnutie_a_odpoved():
    with tempfile.TemporaryDirectory() as td:
        s = _sys(td)
        r1 = s.spracuj_pozadavku("analyzuj situaciu", identifikator_relacie="r1")
        orig = s.metakognicia.vyhodnot

        def neistota(kog, ctx=None):
            m = orig(kog, ctx)
            m.neistota = 0.9
            m.istota = 0.1
            m.potrebuje_vstup = True
            m.rozpory = ["rozpor"]
            return m

        s.metakognicia.vyhodnot = neistota
        r2 = s.spracuj_pozadavku("analyzuj situaciu", identifikator_relacie="r2")
        assert r1.metadata["rezim_odpovede"] != r2.metadata["rezim_odpovede"]
        assert r1.odpoved != r2.odpoved
        plan = [k for k in r2.kroky if k.nazov_kroku == "planovanie"][0].vystup
        assert plan["rezim_odpovede"] in {"ziadat_doplnenie", "opatrny"}
        assert r2.metadata["rezim_odpovede"] in {"ziadat_doplnenie", "opatrny"}


def test_na3_zivotny_cyklus_a_diagnostika_reflektuju_stav():
    with tempfile.TemporaryDirectory() as td:
        s = _sys(td)
        r = s.spracuj_pozadavku("ok", identifikator_relacie="r1")
        assert r.uspesna
        stav = s.zivotny_cyklus.zdravotny_stav()
        assert stav["kognicia"]["stav"] == "ok"
        assert stav["rozhodovanie"]["stav"] == "ok"
        diag = s.diagnostika.stav(stav)
        assert diag["komponenty"]["kognicia"]["stav"] == "ok"

        def boom(*a, **k):
            raise RuntimeError("boom")

        s.rozhodovac.vytvor_plan = boom
        r2 = s.spracuj_pozadavku("zlyha", identifikator_relacie="r2")
        assert r2.stav == "chyba"
        assert s.zivotny_cyklus.zdravotny_stav()["rozhodovanie"]["stav"] == "chyba"


def test_na4_opakovane_spracovanie_sa_aktivuje_a_ma_vplyv():
    with tempfile.TemporaryDirectory() as td:
        s = _sys(td)
        orig = s.metakognicia.vyhodnot

        def neistota(kog, ctx=None):
            m = orig(kog, ctx)
            m.neistota = 0.8
            m.istota = 0.2
            m.potrebuje_vstup = True
            m.rozpory = ["r"]
            return m

        s.metakognicia.vyhodnot = neistota
        r = s.spracuj_pozadavku("nejasny vstup", identifikator_relacie="r1")
        krok = [k for k in r.kroky if k.nazov_kroku == "opakovane_spracovanie"]
        assert krok, "opakovane_spracovanie sa malo aktivovat"
        assert krok[0].uspesny is True
        assert krok[0].vystup["iteracie"] >= 1
        assert r.metadata["rezim_odpovede"] in {"ziadat_doplnenie", "opatrny"}


def test_na5_prazdny_a_neplatny_vstup_su_korektne_odmietnute():
    with tempfile.TemporaryDirectory() as td:
        s = _sys(td)
        for obsah, kod in [("", "PRAZDNY_VSTUP"), ("   ", "PRAZDNY_VSTUP"), ("\n\t", "PRAZDNY_VSTUP")]:
            r = s.spracuj_pozadavku(obsah)
            assert r.uspesna is False
            assert r.stav == "chyba"
            assert r.kod_chyby == kod
        r2 = s.spracuj_pozadavku(None)  # type: ignore[arg-type]
        assert r2.kod_chyby == "NEPLATNY_VSTUP_TYP"
        r3 = s.spracuj_pozadavku("ok", typ_vstupu="video")
        assert r3.kod_chyby == "NEPLATNY_TYP_VSTUPU"
        r4 = s.spracuj_pozadavku("x" * 8001)
        assert r4.kod_chyby == "VSTUP_PRILIS_DLHY"


def test_na1_vymaz_kontext_bez_relacie_nemaze_ine_relacie():
    with tempfile.TemporaryDirectory() as td:
        s = _sys(td)
        s.pamat.pracovna.nastav_kontext("a", "1", relacia_id="A")
        s.pamat.pracovna.nastav_kontext("b", "2", relacia_id="B")
        s.pamat.pracovna.vymaz_kontext()  # bez relacie - iba global
        assert s.pamat.kontext_pre_spracovanie("", relacia_id="A")["kontext"].get("a") == "1"
        assert s.pamat.kontext_pre_spracovanie("", relacia_id="B")["kontext"].get("b") == "2"
        s.pamat.pracovna.vymaz_vsetky_kontexty()
        assert s.pamat.kontext_pre_spracovanie("", relacia_id="A")["kontext"] == {}
        assert s.pamat.kontext_pre_spracovanie("", relacia_id="B")["kontext"] == {}


def test_na4_opakovane_spracovanie_pouziva_nove_dokazy():
    with tempfile.TemporaryDirectory() as td:
        s = _sys(td)
        # seed conflicting experiences so re-evaluation can find them
        s.pamat.uloz_dlhodobo("semanticka", "nejasny vstup je bezpecny", {"stav_poznatku": "potvrdene"}, "test", 0.9)
        s.pamat.uloz_dlhodobo("semanticka", "nejasny vstup je rizikovy", {"stav_poznatku": "spochybnene"}, "test", 0.8)
        orig = s.metakognicia.vyhodnot
        calls = {"n": 0}

        def neistota(kog, ctx=None):
            m = orig(kog, ctx)
            calls["n"] += 1
            # first evaluation high uncertainty, later evaluations reflect found conflicts/evidence
            if calls["n"] == 1:
                m.neistota = 0.8
                m.istota = 0.2
                m.potrebuje_vstup = True
                m.rozpory = ["r"]
            return m

        s.metakognicia.vyhodnot = neistota
        r = s.spracuj_pozadavku("nejasny vstup", identifikator_relacie="r1")
        op = [k for k in r.kroky if k.nazov_kroku == "opakovane_spracovanie"]
        assert op and op[0].uspesny
        # re-evaluation ran metakognicia multiple times (initial + iterations)
        assert calls["n"] >= 2
        assert "pouzite_skusenosti" in op[0].vystup


def test_degradovana_dlhodoba_pamat_nezastavi_system():
    with tempfile.TemporaryDirectory() as td:
        s = _sys(td)
        s.spracuj_pozadavku("seed", identifikator_relacie="r1")
        p = Path(td) / "ulozisko" / "data" / "dlhodoba_pamat_test.json"
        bak = p.with_suffix(".json.bak")
        p.write_text("{bad", encoding="utf-8")
        if bak.exists():
            bak.write_text("{bad2", encoding="utf-8")
        s2 = _sys(td)
        r = s2.spracuj_pozadavku("after damage", identifikator_relacie="r2")
        assert r.stav == "dokoncena"
        assert r.uspesna is True
        assert r.metadata.get("dlhodoba_pamat_stav") == "degradovana"
        krok = [k for k in r.kroky if k.nazov_kroku == "dlhodoba_pamat"][0]
        assert krok.vystup.get("ulozene") is False
        assert krok.vystup.get("stav") == "degradovana"
