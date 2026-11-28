"""Testy pre priestorové uvažovanie (spatial reasoning)."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import pytest

from jadro.spatial.spatialni_uvahovanie import (
    PriestorovyObjekt,
    PriestorovyVzťah,
    PriestorovyRamek,
    PriestorovýModel,
    SpatialnyUvahovanie,
)


class TestPriestorovyObjekt:
    """Testy pre PriestorovyObjekt."""

    def test_vytvorenie_objektu(self) -> None:
        "Test vytvorenia priestorového objektu."
        objekt = PriestorovyObjekt(
            identifikátor="test-objekt",
            popis="Testový objekt",
        )
        assert objekt.identifikátor == "test-objekt"
        assert objekt.popis == "Testový objekt"
        assert objekt.typ == "fyzický"
        assert objekt.pozícia == (0.0, 0.0, 0.0)
        assert objekt.orientácia == (0.0, 0.0, 0.0)
        assert objekt.dimenzie == (1.0, 1.0, 1.0)
        assert objekt.masa == 1.0
        assert objekt.pevnosť == 1.0

    def test_objekt_s_vlastnosťami(self) -> None:
        "Test objektu s vlastnými vlastnosťami."
        objekt = PriestorovyObjekt(
            identifikátor="objekt-2",
            popis="Objekt so svojimi rozmermi",
            typ="fyzický",
            pozícia=(1.0, 2.0, 3.0),
            orientácia=(0.5, 1.0, 0.0),
            dimenzie=(2.0, 3.0, 4.0),
            masa=5.0,
            pevnosť=0.8,
        )
        assert objekt.pozícia == (1.0, 2.0, 3.0)
        assert objekt.orientácia == (0.5, 1.0, 0.0)
        assert objekt.dimenzie == (2.0, 3.0, 4.0)
        assert objekt.masa == 5.0
        assert objekt.pevnosť == 0.8


class TestPriestorovyVzťah:
    """Testy pre PriestorovyVzťah."""

    def test_vytvorenie_vzťahu(self) -> None:
        "Test vytvorenia priestorového vzťahu."
        vzťah = PriestorovyVzťah(
            identifikátor="vzťah-1",
            zdroj_identifikátor="objekt-a",
            cieľ_identifikátor="objekt-b",
            typ_vzťahu="vzdialenosť",
            vzdialenosť=5.0,
        )
        assert vzťah.identifikátor == "vzťah-1"
        assert vzťah.zdroj_identifikátor == "objekt-a"
        assert vzťah.cieľ_identifikátor == "objekt-b"
        assert vzťah.typ_vzťahu == "vzdialenosť"
        assert vzťah.vzdialenosť == 5.0

    def test_typy_vzťahov(self) -> None:
        "Test rôznych typov priestorových vzťahov."
        typy = ["vzdialenosť", "smer", "sousedstvo", "obsahuje", "súčasť"]
        for t in typy:
            vzťah = PriestorovyVzťah(
                identifikátor=f"vzťah-{t}",
                zdroj_identifikátor="a",
                cieľ_identifikátor="b",
                typ_vzťahu=t,
            )
            assert vzťah.typ_vzťahu == t


class TestPriestorovyRamek:
    """Testy pre PriestorovyRamek."""

    def test_vytvorenie_rámu(self) -> None:
        "Test vytvorenia priestorového rámec."
        rámec = PriestorovyRamek(
            identifikátor="rámec-1",
            meno="mestská časť",
        )
        assert rámec.identifikátor == "rámec-1"
        assert rámec.meno == "mestská časť"


class TestPriestorovýModel:
    """Testy pre PriestorovýModel."""

    def test_vytvorenie_modelu(self) -> None:
        "Test vytvorenia priestorového modelu."
        model = PriestorovýModel()
        assert model.objekty == {}
        assert model.vzťahy == {}
        assert model.rámce == {}

    def test_pridaj_objekt_do_modelu(self) -> None:
        "Test pridania objektu do modelu."
        model = PriestorovýModel()
        objekt = PriestorovyObjekt(
            identifikátor="test-objekt",
            popis="Test",
        )
        model.objekty["test-objekt"] = objekt
        assert "test-objekt" in model.objekty


class TestSpatialnyUvahovanie:
    """Testy pre SpatialnyUvahovanie."""

    def test_inicializacia(self) -> None:
        "Test inicializácie SpatialnyUvahovanie."
        uvahovanie = SpatialnyUvahovanie()
        assert uvahovanie.priestorový_model is not None
        assert uvahovanie.priestorový_model.objekty == {}

    def test_pridaj_objekt(self) -> None:
        "Test pridania objektu."
        uvahovanie = SpatialnyUvahovanie()
        objekt = uvahovanie.pridej_objekt(
            identifikátor="test-objekt",
            popis="Testový objekt",
        )
        assert objekt.identifikátor == "test-objekt"
        assert "test-objekt" in uvahovanie.priestorový_model.objekty

    def test_aktualizuj_pozíciu(self) -> None:
        "Test aktualizácie pozície."
        uvahovanie = SpatialnyUvahovanie()
        uvahovanie.pridej_objekt(
            identifikátor="test-objekt",
            popis="Testový objekt",
        )
        nová_pozícia = (5.0, 6.0, 7.0)
        výsledok = uvahovanie.aktualizuj_pozíciu(
            identifikátor="test-objekt",
            nová_pozícia=nová_pozícia,
        )
        assert výsledok is not None
        assert výsledok.pozícia == nová_pozícia

    def test_získaj_vzťah(self) -> None:
        "Test získanie vzťahu."
        uvahovanie = SpatialnyUvahovanie()
        uvahovanie.pridej_objekt(
            identifikátor="objekt-a",
            popis="Prvý objekt",
        )
        uvahovanie.pridej_objekt(
            identifikátor="objekt-b",
            popis="Druhá objekt",
        )
        vzťah = uvahovanie.nastav_vzťah(
            zdroj_identifikátor="objekt-a",
            cieľ_identifikátor="objekt-b",
            typ_vzťahu="vzdialenosť",
            vzdialenosť=10.0,
        )
        assert vzťah is not None
        získaný = uvahovanie.získaj_vzťah(vzťah.identifikátor)
        assert získaný is not None
        assert získaný.vzdialenosť == 10.0

    def test_zisti_vzťah_medzi(self) -> None:
        "Test zistenia vzťahu medzi dvoma objekmi."
        uvahovanie = SpatialnyUvahovanie()
        uvahovanie.pridej_objekt(
            identifikátor="objekt-a",
            popis="Prvý objekt",
            pozícia=(0.0, 0.0, 0.0),
        )
        uvahovanie.pridej_objekt(
            identifikátor="objekt-b",
            popis="Druhá objekt",
            pozícia=(3.0, 4.0, 0.0),
        )

        vzťah = uvahovanie.zisti_vzťah_medzi("objekt-a", "objekt-b")
        assert vzťah is not None
        assert vzťah.zdroj_identifikátor == "objekt-a"
        assert vzťah.cieľ_identifikátor == "objekt-b"
        # Vzdialenosť by mala byť 5.0 (3-4-5 triangle)
        assert abs(vzťah.vzdialenosť - 5.0) < 0.1

    def test_predpovej_pozíciu(self) -> None:
        "Test predpovede pozície."
        uvahovanie = SpatialnyUvahovanie()
        uvahovanie.pridej_objekt(
            identifikátor="test-objekt",
            popis="Testový objekt",
            pozícia=(1.0, 2.0, 3.0),
        )

        predpoklad = uvahovanie.predpovej_pozíciu("test-objekt", horison=1)
        # Jedna poloha nestačí na odhad rýchlosti; nevymýšľame nulový pohyb.
        assert predpoklad is None

    def test_predikcia_vychadza_z_dvoch_casovanych_pozorovani(self) -> None:
        uvahovanie = SpatialnyUvahovanie()
        uvahovanie.pridej_objekt(
            identifikátor="pohyb",
            popis="Objekt s pozorovanou trajektóriou",
            pozícia=(0.0, 0.0, 0.0),
            čas=0.0,
        )
        uvahovanie.aktualizuj_pozíciu("pohyb", (2.0, 4.0, 0.0), čas=2.0)

        vysledok = uvahovanie.predpovej_pozíciu("pohyb", horison=10)

        assert vysledok is not None
        assert vysledok["predpokladaná_pozícia"] == (3.0, 6.0, 0.0)
        assert vysledok["čas_predikcie"] == 3.0
        assert vysledok["rýchlosť_z_pozorovaní"] == (1.0, 2.0, 0.0)
        assert vysledok["zdroj"] == "lineárna_extrapolácia_z_dvoch_posledných_pozorovaní"
        assert vysledok["je_pozorovanie"] is False
        assert vysledok["istota"] == 0.5

    def test_predikcia_odmietne_neusporiadany_cas_a_neplatny_horizont(self) -> None:
        uvahovanie = SpatialnyUvahovanie()
        uvahovanie.pridej_objekt("pohyb", "Test", pozícia=(0.0, 0.0, 0.0), čas=2.0)
        uvahovanie.aktualizuj_pozíciu("pohyb", (5.0, 0.0, 0.0), čas=1.0)
        assert uvahovanie.predpovej_pozíciu("pohyb") is None
        uvahovanie.aktualizuj_pozíciu("pohyb", (7.0, 0.0, 0.0), čas=3.0)
        assert uvahovanie.predpovej_pozíciu("pohyb", horison=0) is None

    def test_predikcia_sa_overi_proti_skutocnemu_pozorovaniu(self) -> None:
        uvahovanie = SpatialnyUvahovanie()
        uvahovanie.pridej_objekt("a", "Objekt A", pozícia=(0.0, 0.0, 0.0), čas=0.0)
        uvahovanie.aktualizuj_pozíciu("a", (2.0, 4.0, 0.0), čas=2.0)
        predikcia = uvahovanie.predpovej_pozíciu("a", horison=10)
        assert predikcia is not None
        assert predikcia["stav_overenia"] == "čaká_na_pozorovanie"

        # Cieľový čas je 3.0; skutočné meranie sa od odhadu líši o 0.5.
        uvahovanie.aktualizuj_pozíciu("a", (3.5, 6.0, 0.0), čas=3.0)
        historia = uvahovanie.get_história_predikcií()

        assert len(historia) == 1
        assert historia[0]["stav_overenia"] == "overená_pozorovaním"
        assert historia[0]["skutočná_pozícia"] == (3.5, 6.0, 0.0)
        assert historia[0]["chyba_osová"] == (0.5, 0.0, 0.0)
        assert historia[0]["chyba_euklidovská"] == 0.5
        zaznamy = [
            z for z in uvahovanie.get_história_operácií()
            if z["typ"] == "vyhodnotenie_priestorovej_predikcie"
        ]
        assert len(zaznamy) == 1
        assert zaznamy[0]["zdroj"] == "časovo_zhodné_pozorovanie"

    def test_ine_pozorovanie_nesmie_overit_predikciu(self) -> None:
        uvahovanie = SpatialnyUvahovanie()
        uvahovanie.pridej_objekt("a", "Objekt A", pozícia=(0.0, 0.0, 0.0), čas=0.0)
        uvahovanie.aktualizuj_pozíciu("a", (2.0, 0.0, 0.0), čas=2.0)
        predikcia = uvahovanie.predpovej_pozíciu("a", horison=10)
        assert predikcia is not None

        uvahovanie.pridej_objekt("b", "Objekt B", pozícia=(8.0, 0.0, 0.0), čas=3.0)
        uvahovanie.aktualizuj_pozíciu("a", (3.0, 0.0, 0.0), čas=3.5)

        stav = uvahovanie.get_história_predikcií()[0]["stav_overenia"]
        assert stav == "čaká_na_pozorovanie"
        assert not any(
            z["typ"] == "vyhodnotenie_priestorovej_predikcie"
            for z in uvahovanie.get_história_operácií()
        )

    def test_rozpoznaj_konflikt(self) -> None:
        "Test rozpoznávania priestorových konfliktov."
        uvahovanie = SpatialnyUvahovanie()
        uvahovanie.pridej_objekt(
            identifikátor="objekt-a",
            popis="Prvý objekt",
            typ="fyzický",
            pozícia=(0.0, 0.0, 0.0),
            dimenzie=(5.0, 1.0, 1.0),
        )
        uvahovanie.pridej_objekt(
            identifikátor="objekt-b",
            popis="Druhá objekt",
            typ="fyzický",
            pozícia=(2.0, 0.0, 0.0),  # Prekrýva sa s objektom-a
            dimenzie=(5.0, 1.0, 1.0),
        )

        konflikt = uvahovanie.rozpoznaj_konflikt("objekt-a", "objekt-b")
        assert konflikt is not None
        assert konflikt["existuje"] is True

    def test_rozpoznaj_bez_konfliktu(self) -> None:
        "Test rozpoznávania bez konfliktu."
        uvahovanie = SpatialnyUvahovanie()
        uvahovanie.pridej_objekt(
            identifikátor="objekt-a",
            popis="Prvý objekt",
            typ="fyzický",
            pozícia=(0.0, 0.0, 0.0),
            dimenzie=(1.0, 1.0, 1.0),
        )
        uvahovanie.pridej_objekt(
            identifikátor="objekt-b",
            popis="Druhá objekt",
            typ="fyzický",
            pozícia=(10.0, 10.0, 10.0),  # Daleko od objektu-a
            dimenzie=(1.0, 1.0, 1.0),
        )

        konflikt = uvahovanie.rozpoznaj_konflikt("objekt-a", "objekt-b")
        assert konflikt is not None
        assert konflikt["existuje"] is False

    def test_získej_prehled(self) -> None:
        "Test získanie prehľadu priestorového modelu."
        uvahovanie = SpatialnyUvahovanie()
        uvahovanie.pridej_objekt(
            identifikátor="objekt-a",
            popis="Prvý objekt",
        )

        prehled = uvahovanie.získej_prehled()
        assert prehled["počet_objektov"] == 1
        assert "objekty" in prehled

    def test_get_história_operácií(self) -> None:
        "Test získanie histórie operácií."
        uvahovanie = SpatialnyUvahovanie()
        uvahovanie.pridej_objekt(
            identifikátor="objekt-a",
            popis="Prvý objekt",
        )

        historia = uvahovanie.get_história_operácií()
        assert len(historia) >= 1
        assert historia[0]["typ"] == "pridaj_objekt"


class TestSpatialnyUvahovanieIntegration:
    """Integračné testy pre priestorové uvažovanie."""

    def test_integracia_s_kauzalnym_modulom(self) -> None:
        "Test integracie s kauzálnym modulem."
        from jadro.kauzalne.kauzalne import KauzálnyModul
        uvahovanie = SpatialnyUvahovanie(kauzálny_modul=KauzálnyModul())

        uvahovanie.pridej_objekt(
            identifikátor="objekt-a",
            popis="Prvý objekt",
        )
        uvahovanie.pridej_objekt(
            identifikátor="objekt-b",
            popis="Druhá objekt",
        )

        # Test nastavenia vzťahu cez kauzálny modul
        vzťah = uvahovanie.nastav_vzťah(
            zdroj_identifikátor="objekt-a",
            cieľ_identifikátor="objekt-b",
            typ_vzťahu="vzdialenosť",
            istota=0.8,
        )
        assert vzťah is not None

    def test_integracia_s_episodickou_pamäťou(self) -> None:
        "Test integracie s episodickou pamäťou (použije sa prístup)."
        uvahovanie = SpatialnyUvahovanie()

        uvahovanie.pridej_objekt(
            identifikátor="test",
            popis="Test",
        )

        # Test get_prehled
        prehled = uvahovanie.získej_prehled()
        assert prehled["počet_objektov"] == 1

    def test_vzdialenosť_vypočítaná(self) -> None:
        "Test výpočtu vzdialenosti."
        uvahovanie = SpatialnyUvahovanie()
        uvahovanie.pridej_objekt(
            identifikátor="objekt-a",
            popis="Prvý objekt",
            pozícia=(0.0, 0.0, 0.0),
        )
        uvahovanie.pridej_objekt(
            identifikátor="objekt-b",
            popis="Druhá objekt",
            pozícia=(3.0, 4.0, 0.0),
        )

        # Výpočet vzdialenosti pred uložením vzťahu
        vzdialenosť = ((3.0 - 0.0) ** 2 + (4.0 - 0.0) ** 2 + (0.0 - 0.0) ** 2) ** 0.5
        vzťah = uvahovanie.nastav_vzťah(
            zdroj_identifikátor="objekt-a",
            cieľ_identifikátor="objekt-b",
            typ_vzťahu="vzdialenosť",
            vzdialenosť=vzdialenosť,
        )
        assert vzťah is not None
        assert abs(vzťah.vzdialenosť - 5.0) < 0.1

    def test_prehled_modelu(self) -> None:
        "Test prehľadu modelu s viacerými objekmi."
        uvahovanie = SpatialnyUvahovanie()

        uvahovanie.pridej_objekt(
            identifikátor="objekt-1",
            popis="Prvý objekt",
            pozícia=(1.0, 1.0, 1.0),
        )
        uvahovanie.pridej_objekt(
            identifikátor="objekt-2",
            popis="Druhá objekt",
            pozícia=(2.0, 2.0, 2.0),
        )
        uvahovanie.pridej_objekt(
            identifikátor="objekt-3",
            popis="Tretí objekt",
            pozícia=(3.0, 3.0, 3.0),
        )

        prehled = uvahovanie.získej_prehled()
        assert prehled["počet_objektov"] == 3
        assert len(prehled["vzťahy"]) == 0  # Žiadne vzťahy nastavené


def test_roundtrip_priestorovy_objekt():
    "Test round-trip pre PriestorovyObjekt."
    objekt = PriestorovyObjekt(
        identifikátor="roundtrip-test",
        popis="Test roundtrip",
        typ="fyzický",
        pozícia=(1.5, 2.5, 3.5),
        dimenzie=(2.0, 3.0, 4.0),
    )
    # Overenie atribútov
    assert objekt.identifikátor == "roundtrip-test"
    assert objekt.popis == "Test roundtrip"
    assert objekt.typ == "fyzický"
    assert objekt.pozícia == (1.5, 2.5, 3.5)
    assert objekt.dimenzie == (2.0, 3.0, 4.0)


def test_vzdialenosť_vypočítaná_triangle():
    "Test výpočtu vzdialenosti 3-4-5 triangle."
    from jadro.spatial.spatialni_uvahovanie import SpatialnyUvahovanie
    uvahovanie = SpatialnyUvahovanie()
    uvahovanie.pridej_objekt(
        identifikátor="a",
        popis="Bod A",
        typ="fyzický",
        pozícia=(0.0, 0.0, 0.0),
    )
    uvahovanie.pridej_objekt(
        identifikátor="b",
        popis="Bod B",
        typ="fyzický",
        pozícia=(3.0, 4.0, 0.0),
    )

    # Výpočet vzdialenosti
    vzdialenosť = ((3.0 - 0.0) ** 2 + (4.0 - 0.0) ** 2 + (0.0 - 0.0) ** 2) ** 0.5
    vzťah = uvahovanie.nastav_vzťah(
        zdroj_identifikátor="a",
        cieľ_identifikátor="b",
        typ_vzťahu="vzdialenosť",
        vzdialenosť=vzdialenosť,
    )
    assert vzťah is not None
    # Vzdialenosť = sqrt(3^2 + 4^2 + 0^2) = 5.0
    assert abs(vzťah.vzdialenosť - 5.0) < 0.01
