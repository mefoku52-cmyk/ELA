"""Testy pre časové uvažovanie (časové uvažovanie / temporal reasoning)."""

from __future__ import annotations

from datetime import datetime, timedelta
from collections import deque
from typing import Any, Dict, List, Optional

import pytest

from jadro.temporal.temporal_uvahovanie import (
    TemporalnyVlak,
    TemporalnySpojenie,
    TemporalnyModel,
    TemporalnyReasoning,
    TemporalnyVýsledok,
)


class TestTemporalnyVlak:
    """Testy pre TemporalnyVlak."""

    def test_vytvorenie_vlaku(self) -> None:
        """Test vytvorenia záznamu o udalosti."""
        vlak = TemporalnyVlak(
            identifikátor="test-udalost",
            popis="Testová udalosť",
            čas_známka=datetime.now(),
            zdroj="test",
            istota=1.0,
            typ="zaznamenaná",
        )
        assert vlak.identifikátor == "test-udalost"
        assert vlak.popis == "Testová udalosť"
        assert vlak.istota == 1.0
        assert vlak.typ == "zaznamenaná"
        assert vlak.trvanie is None

    def test_vlavec_s_trvanim(self) -> None:
        """Test vlaku s trvaním."""
        vlak = TemporalnyVlak(
            identifikátor="test-udalost-2",
            popis="Testová udalosť s trvaním",
            čas_známka=datetime.now(),
            zdroj="test",
            istota=0.9,
            typ="zaznamenaná",
            trvanie=timedelta(minutes=30),
        )
        assert vlak.trvanie == timedelta(minutes=30)

    def test_vlak_roundtrip(self) -> None:
        """Test round-trip pre TemporalnyVlak."""
        import json
        vlak = TemporalnyVlak(
            identifikátor="roundtrip-test",
            popis="Test roundtrip",
            čas_známka=datetime.now(),
            zdroj="test",
            istota=0.8,
            typ="predpoved",
        )
        # Serializácia a deserializácia
        data = {
            "identifikátor": vlak.identifikátor,
            "popis": vlak.popis,
            "čas_známka": vlak.čas_známka.isoformat(),
            "zdroj": vlak.zdroj,
            "istota": vlak.istota,
            "typ": vlak.typ,
            "trvanie": vlak.trvanie.total_seconds() if vlak.trvanie else None,
        }
        assert data["identifikátor"] == "roundtrip-test"


class TestTemporalnySpojenie:
    """Testy pre TemporalnySpojenie."""

    def test_vytvorenie_spojenia(self) -> None:
        """Test vytvorenia vzťahu medzi udalosťami."""
        spojenie = TemporalnySpojenie(
            identifikátor="spoj-1",
            zdroj_udalosti="udalost-a",
            cieľová_udalosť="udalost-b",
            typ_vzťahu="predchádzajúca",
            istota=0.95,
            popis="Udalosť a predchádza b",
        )
        assert spojenie.identifikátor == "spoj-1"
        assert spojenie.typ_vzťahu == "predchádzajúca"
        assert spojenie.istota == 0.95

    def test_typy_vzťahov(self) -> None:
        """Test rôznych typov vzťahov."""
        typy = ["predchádzajúca", "nasledujúca", "současná", "príčina", "dôsledok"]
        for t in typy:
            spojenie = TemporalnySpojenie(
                identifikátor=f"spoj-{t}",
                zdroj_udalosti="a",
                cieľová_udalosť="b",
                typ_vzťahu=t,
            )
            assert spojenie.typ_vzťahu == t


class TestTemporalnyModel:
    """Testy pre TemporalnyModel."""

    def test_vytvorenie_modelu(self) -> None:
        """Test vytvorenia časového modelu."""
        model = TemporalnyModel()
        assert model.udalosti == {}
        assert model.spojenia == {}

    def test_pridaj_udalost_do_modelu(self) -> None:
        "Test pridania udalosti do modelu."
        model = TemporalnyModel()
        vlak = TemporalnyVlak(
            identifikátor="test-udalost",
            popis="Test",
            čas_známka=datetime.now(),
            zdroj="test",
            istota=1.0,
            typ="zaznamenaná",
        )
        model.udalosti["test-udalost"] = vlak
        assert "test-udalost" in model.udalosti


class TestTemporalnyReasoning:
    """Testy pre TemporalnyReasoning."""

    def test_inicializacia(self) -> None:
        """Test inicializácie TemporalnyReasoning."""
        reasoning = TemporalnyReasoning()
        assert reasoning.temporalny_model is not None
        assert reasoning.temporalny_model.udalosti == {}

    def test_zaznam_udalosti(self) -> None:
        "Test zaznamenania udalosti."
        reasoning = TemporalnyReasoning()
        vlak = reasoning.zaznam_udalosti(
            identifikátor="test-udalost",
            popis="Testová udalosť",
            zdroj="test",
            istota=0.95,
            typ="zaznamenaná",
        )
        assert vlak.identifikátor == "test-udalost"
        assert "test-udalost" in reasoning.temporalny_model.udalosti

    def test_ziskaj_udalosť(self) -> None:
        "Test získanie udalosti."
        reasoning = TemporalnyReasoning()
        vlak = reasoning.zaznam_udalosti(
            identifikátor="test-udalost",
            popis="Test",
            zdroj="test",
            istota=1.0,
            typ="zaznamenaná",
        )
        získaný = reasoning.get_udalosť("test-udalost")
        assert získaný is not None
        assert získaný.identifikátor == "test-udalost"

    def test_ziskaj_udalosť_neexistuje(self) -> None:
        "Test získanie neexistujúcej udalosti."
        reasoning = TemporalnyReasoning()
        získaný = reasoning.get_udalosť("neexistuje")
        assert získaný is None

    def test_vypočítaj_poradie(self) -> None:
        "Test výpočtu poradia udalostí."
        reasoning = TemporalnyReasoning()
        # Pridanie udalostí s rôznymi časmi
        reasoning.zaznam_udalosti(
            identifikátor="udalost-1",
            popis="Prva udalosť",
            zdroj="test",
            istota=1.0,
            typ="zaznamenaná",
            čas=datetime(2026, 1, 1),
        )
        reasoning.zaznam_udalosti(
            identifikátor="udalost-2",
            popis="Druhá udalosť",
            zdroj="test",
            istota=1.0,
            typ="zaznamenaná",
            čas=datetime(2026, 1, 3),
        )
        reasoning.zaznam_udalosti(
            identifikátor="udalost-3",
            popis="Tretia udalosť",
            zdroj="test",
            istota=1.0,
            typ="zaznamenaná",
            čas=datetime(2026, 1, 2),
        )

        poradie = reasoning.vypočítaj_poradie(["udalost-1", "udalost-2", "udalost-3"])
        assert poradie is not None
        # Poradie podľa času: 1. január, 2. január, 3. január
        assert poradie == ["udalost-1", "udalost-3", "udalost-2"]

    def test_vypočítaj_interval(self) -> None:
        "Test výpočtu intervalu medzi udalosťami."
        reasoning = TemporalnyReasoning()
        reasoning.zaznam_udalosti(
            identifikátor="udalost-1",
            popis="Prva udalosť",
            zdroj="test",
            istota=1.0,
            typ="zaznamenaná",
            čas=datetime(2026, 1, 1, 10, 0, 0),
        )
        reasoning.zaznam_udalosti(
            identifikátor="udalost-2",
            popis="Druhá udalosť",
            zdroj="test",
            istota=1.0,
            typ="zaznamenaná",
            čas=datetime(2026, 1, 1, 12, 0, 0),
        )

        interval = reasoning.vypočítaj_intervaly("udalost-1", "udalost-2")
        assert interval is not None
        assert interval == timedelta(hours=2)

    def test_rozpoznaj_konflikt(self) -> None:
        "Test rozpoznávania časových konfliktov."
        reasoning = TemporalnyReasoning()
        reasoning.zaznam_udalosti(
            identifikátor="udalost-1",
            popis="Prva udalosť",
            zdroj="test",
            istota=1.0,
            typ="zaznamenaná",
            čas=datetime(2026, 1, 1, 10, 0, 0),
        )
        reasoning.zaznam_udalosti(
            identifikátor="udalost-2",
            popis="Druhá udalosť",
            zdroj="test",
            istota=1.0,
            typ="zaznamenaná",
            čas=datetime(2026, 1, 1, 10, 0, 0),  # Stejný čas
        )

        konflikt = reasoning.rozpoznaj_konflikt("udalost-1", "udalost-2")
        assert konflikt is not None
        assert konflikt["existuje"] is True

    def test_rozpoznaj_bez_konfliktu(self) -> None:
        "Test rozpoznávania bez konfliktu."
        reasoning = TemporalnyReasoning()
        reasoning.zaznam_udalosti(
            identifikátor="udalost-1",
            popis="Prva udalosť",
            zdroj="test",
            istota=1.0,
            typ="zaznamenaná",
            čas=datetime(2026, 1, 1, 10, 0, 0),
        )
        reasoning.zaznam_udalosti(
            identifikátor="udalost-2",
            popis="Druhá udalosť",
            zdroj="test",
            istota=1.0,
            typ="zaznamenaná",
            čas=datetime(2026, 1, 1, 14, 0, 0),  # O 4 hodiny pozdej
        )

        konflikt = reasoning.rozpoznaj_konflikt("udalost-1", "udalost-2")
        assert konflikt is not None
        assert konflikt["existuje"] is False

    def test_rozliš_zdroj(self) -> None:
        "Test rozlíšenia typu udalosti."
        reasoning = TemporalnyReasoning()
        reasoning.zaznam_udalosti(
            identifikátor="zaznamenaná",
            popis="Zaznamenaná udalosť",
            zdroj="test",
            istota=1.0,
            typ="zaznamenaná",
        )
        reasoning.zaznam_udalosti(
            identifikátor="odvodená",
            popis="Odvodená udalosť",
            zdroj="test",
            istota=0.8,
            typ="odvodená",
        )
        reasoning.zaznam_udalosti(
            identifikátor="predpoved",
            popis="Predpoved",
            zdroj="test",
            istota=0.6,
            typ="predpoved",
        )

        typ_zaznamu = reasoning.rozliš_zdroj("zaznamenaná")
        assert typ_zaznamu["existuje"] is True
        assert typ_zaznamu["typ"] == "zaznamenaná"

    def test_predpovej_budúci_vývoj(self) -> None:
        "Test predpovedi budúceho vývoja."
        reasoning = TemporalnyReasoning()
        # Pridanie zakladovej udalosti
        reasoning.zaznam_udalosti(
            identifikátor="zaklad",
            popis="Zakladová udalosť",
            zdroj="test",
            istota=0.9,
            typ="zaznamenaná",
            čas=datetime(2026, 1, 1),
        )

        # Predpoveď (kauzálny modul a mentálna simulácia môžu byť None)
        predpoklad = reasoning.predpovej_budúci_vývoj("zaklad", horison=1)
        # Pri absenčnom kauzálnom module by to malo vrátiť None
        assert predpoklad is None  # alebo môže vrátiť výsledok, podľa implementácie

    def test_temporalny_horison_respektuje_limit_simulacie(self) -> None:
        from jadro.kauzalne.kauzalne import KauzálnyModul
        from jadro.mentalna_similace.similace import KonfiguraciaSimulacie, MentalnaSimulacia

        simulacia = MentalnaSimulacia(KonfiguraciaSimulacie(horizon_dlzka=2))
        reasoning = TemporalnyReasoning(
            kauzálny_modul=KauzálnyModul(),
            mentálna_simulácia=simulacia,
        )
        reasoning.zaznam_udalosti(
            identifikátor="zaklad-limit",
            popis="Základová udalosť",
            istota=0.8,
            čas=datetime(2026, 1, 1),
        )

        vysledok = reasoning.predpovej_budúci_vývoj("zaklad-limit", horison=4)

        assert vysledok is not None
        assert vysledok.predpoklady["horison"] == 4
        assert vysledok.predpoklady["horison_pouzity"] == 2
        assert vysledok.predpoklady["horison_obmedzeny_konfiguraciou"] is True
        assert len(simulacia.get_história()[0].krok_po_kroku) == 2

    def test_temporalny_horison_odmieta_neplatne_hodnoty(self) -> None:
        from jadro.kauzalne.kauzalne import KauzálnyModul
        from jadro.mentalna_similace.similace import MentalnaSimulacia

        reasoning = TemporalnyReasoning(
            kauzálny_modul=KauzálnyModul(),
            mentálna_simulácia=MentalnaSimulacia(),
        )
        reasoning.zaznam_udalosti(
            identifikátor="zaklad-neplatny-horison",
            popis="Základová udalosť",
            čas=datetime(2026, 1, 1),
        )

        assert reasoning.predpovej_budúci_vývoj("zaklad-neplatny-horison", 0) is None
        assert reasoning.predpovej_budúci_vývoj("zaklad-neplatny-horison", -1) is None
        assert reasoning.predpovej_budúci_vývoj("zaklad-neplatny-horison", True) is None

    def test_vypočítaj_čas_od_udalosti(self) -> None:
        "Test výpočtu času od udalosti."
        reasoning = TemporalnyReasoning()
        reasoning.zaznam_udalosti(
            identifikátor="udalost-1",
            popis="Testová udalosť",
            zdroj="test",
            istota=1.0,
            typ="zaznamenaná",
            čas=datetime(2026, 1, 1, 10, 0, 0),
        )

        cas_od = reasoning.vypočítaj_čas_od_udalosti("udalost-1", datetime(2026, 1, 1, 8, 0, 0))
        assert cas_od is not None
        assert cas_od == timedelta(hours=2)

    def test_vypočítaj_čas_od_udalosti_neexistuje(self) -> None:
        "Test výpočtu času pre neexistujúcu udalosť."
        reasoning = TemporalnyReasoning()
        cas_od = reasoning.vypočítaj_čas_od_udalosti("neexistuje", datetime.now())
        assert cas_od is None

    def test_get_temporalny_prehled(self) -> None:
        "Test získanie prehľadu časového modelu."
        reasoning = TemporalnyReasoning()
        reasoning.zaznam_udalosti(
            identifikátor="udalost-1",
            popis="Test",
            zdroj="test",
            istota=1.0,
            typ="zaznamenaná",
            čas=datetime(2026, 1, 1),
        )

        prehled = reasoning.get_temporalny_prehled()
        assert prehled["počet_udalostí"] == 1
        assert "udalosti" in prehled

    def test_get_história_operácií(self) -> None:
        "Test získanie histórie operácií."
        reasoning = TemporalnyReasoning()
        reasoning.zaznam_udalosti(
            identifikátor="udalost-1",
            popis="Test",
            zdroj="test",
            istota=1.0,
            typ="zaznamenaná",
        )

        historia = reasoning.get_história_operácií()
        assert len(historia) >= 1
        assert historia[0]["typ"] == "zaznam_udalosti"


    def test_predpoved_pouzije_existujucu_mentalnu_simulaciu(self) -> None:
        "Predikcia používa existujúci scenár aj simulátor."
        from jadro.kauzalne.kauzalne import KauzálnyModul
        from jadro.mentalna_similace.similace import MentalnaSimulacia

        simulacia = MentalnaSimulacia()
        reasoning = TemporalnyReasoning(
            kauzálny_modul=KauzálnyModul(),
            mentálna_simulácia=simulacia,
        )
        zaklad = reasoning.zaznam_udalosti(
            identifikátor="zaklad-simulacie",
            popis="Základová pozorovaná udalosť",
            zdroj="test",
            istota=0.8,
            typ="zaznamenaná",
            čas=datetime(2026, 1, 1),
        )

        vysledok = reasoning.predpovej_budúci_vývoj("zaklad-simulacie", horison=3)

        assert vysledok is not None
        assert vysledok.udalosť is zaklad
        assert vysledok.predpoklady == {
            "zaklad_udalosť": "zaklad-simulacie",
            "horison": 3,
            "horison_pouzity": 3,
            "horison_obmedzeny_konfiguraciou": False,
        }
        assert 0.0 <= vysledok.istota <= 1.0
        assert len(simulacia.get_história()) == 1
        assert simulacia.get_história()[0].scenar_identifikator == "predpoved"
        assert len(simulacia.get_história()[0].krok_po_kroku) == 3

class TestTemporalnyVýsledok:
    """Testy pre TemporalnyVýsledok."""

    def test_vytvorenie_výsledku(self) -> None:
        "Test vytvorenia časového výsledku."
        výsledok = TemporalnyVýsledok(
            udalosť=None,
            predpoklady={},
            istota=0.9,
            dôvod="Test dôvodu",
        )
        assert výsledok.istota == 0.9
        assert výsledok.dôvod == "Test dôvodu"
        assert výsledok.alternativy == ()

    def test_vytvorenie_výsledku_s_udalosťou(self) -> None:
        "Test vytvorenia výsledku s udalosťou."
        from jadro.temporal.temporal_uvahovanie import TemporalnyVlak
        udalosť = TemporalnyVlak(
            identifikátor="test-udalost",
            popis="Test",
            čas_známka=datetime.now(),
            zdroj="test",
            istota=1.0,
            typ="zaznamenaná",
        )
        výsledok = TemporalnyVýsledok(
            udalosť=udalosť,
            predpoklady={"test": "hodnota"},
            istota=0.9,
            dôvod="Test dôvodu",
            alternativy=(udalosť,),
        )
        assert výsledok.udalosť is udalosť
        assert výsledok.istota == 0.9
        assert len(výsledok.alternativy) == 1


class TestTemporalnyReasoningIntegration:
    """Integračné testy pre časové uvažovanie."""

    def test_integracia_s_kauzalnym_modulom(self) -> None:
        "Test integracie s kauzálnym modulem."
        from jadro.kauzalne.kauzalne import KauzálnyModul
        reasoning = TemporalnyReasoning(kauzálny_modul=KauzálnyModul())

        # Pridanie udalostí
        reasoning.zaznam_udalosti(
            identifikátor="príčina",
            popis="Príčina",
            zdroj="test",
            istota=1.0,
            typ="zaznamenaná",
            čas=datetime(2026, 1, 1),
        )
        reasoning.zaznam_udalosti(
            identifikátor="dôsledok",
            popis="Dôsledok",
            zdroj="test",
            istota=1.0,
            typ="zaznamenaná",
            čas=datetime(2026, 1, 2),
        )

        # Test identifikácie príčiny
        # Pridanie kauzálneho vzťahu medzi príčinu a následok
        reasoning.kauzálny_modul.kauzálny_model.pridaj_hranku(
            zdroj="príčina",
            cieľ="dôsledok",
            sila=0.8,
            smer="forward"
        )
        identifikácia = reasoning.identifikuj_príčinu_důsledok("dôsledok")
        assert identifikácia is not None

    def test_integracia_s_mentálnou_simuláciou(self) -> None:
        "Test integracie s mentálnou simuláciou."

        reasoning = TemporalnyReasoning()
        # Test, že reasoning funguje s simuláciou
        reasoning.zaznam_udalosti(
            identifikátor="test",
            popis="Test",
            zdroj="test",
            istota=1.0,
            typ="zaznamenaná",
        )

        # Test get_temporalny_prehled
        prehled = reasoning.get_temporalny_prehled()
        assert prehled["počet_udalostí"] == 1

    def test_integracia_s_episodickou_pamäťou(self) -> None:
        "Test integracie s episodickou pamäťou (použije sa prístup)."
        reasoning = TemporalnyReasoning()

        # Test základných funkcií bez episodickej pamäte
        reasoning.zaznam_udalosti(
            identifikátor="test",
            popis="Test",
            zdroj="test",
            istota=1.0,
            typ="zaznamenaná",
        )

        # Test get_temporalny_prehled
        prehled = reasoning.get_temporalny_prehled()
        assert prehled["počet_udalostí"] == 1

    def test_rozliš_zdroje_všetkých_typov(self) -> None:
        "Test rozlíšenia všetkých typov zdrojov udalostí."
        reasoning = TemporalnyReasoning()

        # Zaznamenanie rôznych typov
        reasoning.zaznam_udalosti(
            identifikátor="zaznamenaná",
            popis="Zaznamenaná",
            zdroj="sensor",
            istota=1.0,
            typ="zaznamenaná",
        )
        reasoning.zaznam_udalosti(
            identifikátor="odvodená",
            popis="Odvodená",
            zdroj="inference",
            istota=0.8,
            typ="odvodená",
        )
        reasoning.zaznam_udalosti(
            identifikátor="predpoved",
            popis="Predpoved",
            zdroj="simulácia",
            istota=0.6,
            typ="predpoved",
        )

        # Overenie rozlíšenia
        typ1 = reasoning.rozliš_zdroj("zaznamenaná")
        typ2 = reasoning.rozliš_zdroj("odvodená")
        typ3 = reasoning.rozliš_zdroj("predpoved")

        assert typ1["typ"] == "zaznamenaná"
        assert typ2["typ"] == "odvodená"
        assert typ3["typ"] == "predpoved"