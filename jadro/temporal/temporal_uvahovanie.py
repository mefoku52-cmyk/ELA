"""Temporal Reasoning: časové uvažovanie a spracovanie časových vzťahov.

Tento modul poskytuje TemporalReasoning, ktorý:
- Spracováva poradie udalostí a ich časové vzťahy
- Rozlišuje minulosť, prítomnosť a budúcnosť
- Spracováva trvanie a intervaly
- Identifikuje príčinné následnosti v čase
- Spracováva časové závislosti medzi krokmi plánov
- Predikuje možný budúci vývoj
- Rozpoznáva oneskorenia, konflikty a časové rozporové situácie

Kľúčové charakteristiky:
- Temporalné závery: rozlíšenie medzi zaznamenanú udalosťou, odvodeným záverom a predpoveďou
- Časové značky so zachovaním zdroja a miery istoty
- Integracia s epizodickou pamäťou, kauzálnym uvažovaním, mentálnou simuláciou,
  pozornosťou a adaptívným plánovaním
- Slovenské názvy a dokumentácia v sláde s existujúcou architektúrou

Triedy:
- TemporalnyVlak: Záznam o udalosti s časovou značkou a metadátmi
- TemporalnySpojenie: Vzťah medzi dvoľí udalosťami
- TemporalnyModel: Celkový časový model systému
- TemporalnyReasoning: Hlavný modul časového uvažovania
"""

from __future__ import annotations

import threading
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple, Union

from jadro.kauzalne.kauzalne import KauzálnyModel, KauzálnyModul
from jadro.hypoteza.hypotety import HypotetickyModul
from jadro.jazyk.jazyk import JazykovaInteligencia
from jadro.metakognicia.vrstva import MetakognitivnaVrstva, HodnotenieKvality
from jadro.planning.adaptivne_planovanie import AdaptívnyPlanovač, AlternativnyPlan
from jadro.spolocne.kontrakty import novy_id
from jadro.spolocne.udalosti import SberacUdalosti
from jadro.pozornost.pozornost import MechanizmusPozornosti
from jadro.mentalna_similace.similace import SimulacnyScenario


@dataclass
class TemporalnyVlak:
    """Záznam o udalosti s časovou značkou a metadátmi."""
    identifikátor: str
    popis: str
    čas_známka: datetime  # Časová značka udalosti
    zdroj: str  # Zdroj udalosti (sensor, užívateľ, simulácia atď.)
    istota: float  # Mierka istoty udalosti
    typ: str  # "zaznamenaná", "odvodená", "predpoved"
    závislosti: Tuple[str, ...] = field(default_factory=tuple)
    trvanie: Optional[timedelta] = None  # Trvanie udalosti
    priority: float = 0.5  # Priorita v plánovaní


@dataclass
class TemporalnySpojenie:
    """Vzťah medzi dvoľí udalosťami."""
    identifikátor: str
    zdroj_udalosti: str
    cieľová_udalosť: str
    typ_vzťahu: str  # "predchádzajúca", "nasledujúca", "současná", "príčina", "dôsledok"
    istota: float = 0.5
    popis: str = ""


@dataclass
class TemporalnyModel:
    """Celkový časový model systému."""
    udalosti: dict[str, TemporalnyVlak] = field(default_factory=dict)
    spojenia: dict[str, TemporalnySpojenie] = field(default_factory=dict)
    aktuálny_cas: datetime = field(default_factory=datetime.now)
    časová_pásma: dict[str, float] = field(default_factory=dict)  # offset v hodinách


@dataclass
class TemporalnyVýsledok:
    """Výsledok časového uvažovania."""
    udalosť: Optional[TemporalnyVlak] = field(default_factory=None)
    predpoklady: Dict[str, Any] = field(default_factory=dict)
    istota: float = 0.0
    dôvod: str = ""
    alternativy: Tuple[TemporalnyVlak, ...] = field(default_factory=tuple)


class TemporalnyReasoning:
    """Hlavný modul časového uvažovania.

    Táto vrstva:
    - Spracováva poradie udalostí a ich časové vzťahy
    - Rozlišuje minulosť, prítomnosť a budúcnosť
    - Spracováva trvanie a intervaly
    - Identifikuje príčinné následnosti v čase
    - Spracováva časové závislosti medzi krokmi plánov
    - Predikuje možný budúci vývoj
    - Rozpoznáva oneskorenia, konflikty a časové rozporové situácie
    - Integruje s epizodickou pamäťou, kauzálnym uvažovaním, mentálnou simuláciou,
      pozornosťou a adaptívným plánovaním
    - Rozlíšuje časové závery medzi zaznamenanú udalosťou, odvodeným záverom a predpoveďou
    """

    def __init__(
        self,
        kauzálny_modul: Optional[KauzálnyModul] = None,
        mentálna_simulácia: Optional[Any] = None,
        episodická_pamäť: Optional[Any] = None,
        pozornost: Optional[MechanizmusPozornosti] = None,
        adaptívny_planovač: Optional[AdaptívnyPlanovač] = None,
        jazyková_inteligencia: Optional[JazykovaInteligencia] = None,
    ) -> None:
        self.kauzálny_modul = kauzálny_modul
        self.mentálna_simulácia = mentálna_simulácia
        self.episodická_pamäť = episodická_pamäť
        self.pozornost = pozornost
        self.adaptívny_planovač = adaptívny_planovač
        self.jazyková_inteligencia = jazyková_inteligencia
        self.temporalny_model = TemporalnyModel()
        self._história_operácií: deque = deque(maxlen=50)
        self._lock = threading.RLock()

    def zaznam_udalosti(
        self,
        identifikátor: str,
        popis: str,
        čas: Optional[datetime] = None,
        zdroj: str = "systém",
        istota: float = 1.0,
        typ: str = "zaznamenaná",
        trvanie: Optional[timedelta] = None,
    ) -> TemporalnyVlak:
        "Zaznamenanie novej udalosti do časového modelu."

        vlak = TemporalnyVlak(
            identifikátor=identifikátor,
            popis=popis,
            čas_známka=čas or datetime.now(),
            zdroj=zdroj,
            istota=istota,
            typ=typ,
            trvanie=trvanie,
        )

        with self._lock:
            self.temporalny_model.udalosti[identifikátor] = vlak
            self._história_operácií.append({
                "typ": "zaznam_udalosti",
                "identifikátor": identifikátor,
                "čas": vlak.čas_známka,
                "istota": istota,
            })

        return vlak

    def get_udalosť(self, identifikátor: str) -> Optional[TemporalnyVlak]:
        "Získanie udalosti podľa identifikátora."
        with self._lock:
            return self.temporalny_model.udalosti.get(identifikátor)

    def vypočítaj_poradie(self, identifikátory: List[str]) -> Optional[List[str]]:
        "Vypočíta poradie udalostí podľa ich časových značiek."

        # Získanie časových značiek
        udalosti = []
        for identifikátor in identifikátory:
            vlak = self.get_udalosť(identifikátor)
            if vlak is not None:
                udalosti.append((identifikátor, vlak.čas_známka))

        if len(udalosti) < 2:
            return None

        # Seřadenie podľa časových značiek
        zoradené = sorted(udalosti, key=lambda x: x[1])
        return [identifikátor for identifikátor, _ in zoradené]

    def vypočítaj_intervaly(self, identifikátor_1: str, identifikátor_2: str) -> Optional[timedelta]:
        "Vypočíta časový interval medzi dvoma udalosťami."

        vlak_1 = self.get_udalosť(identifikátor_1)
        vlak_2 = self.get_udalosť(identifikátor_2)

        if vlak_1 is None or vlak_2 is None:
            return None

        return abs(vlak_2.čas_známka - vlak_1.čas_známka)

    def vypočítaj_čas_od_udalosti(self, identifikátor: str, od_času: datetime) -> Optional[timedelta]:
        "Vypočíta čas od zadaného momenta k udalosti."

        vlak = self.get_udalosť(identifikátor)
        if vlak is None:
            return None

        return abs(vlak.čas_známka - od_času)

    def identifikuj_príčinu_důsledok(self, identifikátor_efektu: str) -> Optional[str]:
        "Identifikuje primárnu príčinu pre daný efekt."

        if self.kauzálny_modul is None:
            return None

        efekt = (identifikátor_efektu or "").strip()
        if not efekt:
            return None

        najlepsie: Optional[str] = None
        najvacsia_sila = -1.0
        for spojenie in self.kauzálny_modul.kauzálny_model.hrany.values():
            if spojenie.cieľ.identifikator == efekt or (
                spojenie.cieľ.popis and spojenie.cieľ.popis == efekt
            ):
                sila = float(spojenie.sila)
                if sila > najvacsia_sila:
                    najvacsia_sila = sila
                    najlepsie = (
                        spojenie.popis
                        or spojenie.zdroj.popis
                        or spojenie.zdroj.identifikator
                    )

        return najlepsie

    def predpovej_budúci_vývoj(self, identifikátor_zakladu: str, horison: int = 1) -> Optional[TemporalnyVýsledok]:
        "Predikuje možný budúci vývoj na základe kauzálnych vzťahov a minulých udalostí."

        if self.kauzálny_modul is None or self.mentálna_simulácia is None:
            return None
        if isinstance(horison, bool) or not isinstance(horison, int) or horison < 1:
            return None

        # Získanie zakladovej udalosti
        zaklad = self.get_udalosť(identifikátor_zakladu)
        if zaklad is None:
            return None

        # Vytvorenie scénára pre mentálnu simuláciu
        scénár = SimulacnyScenario(
            identifikator="predpoved",
            popis="Predpoved budúceho vývoja",
            vstupné_parametre={
                "priorita": zaklad.istota,
                "neistota": 1 - zaklad.istota,
                "horison_krokov": horison,
            },
        )

        # Spustenie mentálnej simulácie
        try:
            výsledok = self.mentálna_simulácia.spust_simuláciu(
                scénár.identifikator,
                scénár.vstupné_parametre,
            )
            return TemporalnyVýsledok(
                udalosť=zaklad,
                predpoklady={
                    "zaklad_udalosť": identifikátor_zakladu,
                    "horison": horison,
                    "horison_pouzity": len(výsledok.krok_po_kroku),
                    "horison_obmedzeny_konfiguraciou": len(výsledok.krok_po_kroku) < horison,
                },
                istota=výsledok.istota_predpovede,
                dôvod="Mentálna simulácia budúceho vývoja",
                alternativy=tuple(),
            )
        except Exception:
            return None

    def rozpoznaj_konflikt(self, identifikátor_1: str, identifikátor_2: str) -> Optional[Dict[str, Any]]:
        "Rozpoznáva časové konflikty medzi dvoma udalosťami."

        vlak_1 = self.get_udalosť(identifikátor_1)
        vlak_2 = self.get_udalosť(identifikátor_2)

        if vlak_1 is None or vlak_2 is None:
            return None

        čas_1 = vlak_1.čas_známka
        čas_2 = vlak_2.čas_známka

        konflikt: Dict[str, Any] = {
            "existuje": False,
            "typ": "",
            "popis": "",
        }

        # Kontrola časových konfliktov
        if abs ((čas_2 - čas_1).total_seconds()) < 1:  # Menej než 1 sekunda
            konflikt["existuje"] = True
            if čas_1 > čas_2:
                konflikt["typ"] = "časové prehliadnutie"
                konflikt["popis"] = f"Udalosť {identifikátor_1} je po {identifikátor_2}"
            else:
                konflikt["typ"] = "časové prehliadnutie"
                konflikt["popis"] = f"Udalosť {identifikátor_2} je po {identifikátor_1}"

        return konflikt

    def rozliš_zdroj(self, identifikátor: str) -> Dict[str, Any]:
        "Rozlíši medzi zaznamenanou udalosťou, odvodeným záverom a predpoveďou."

        vlak = self.get_udalosť(identifikátor)
        if vlak is None:
            return {"existuje": False}

        return {
            "existuje": True,
            "typ": vlak.typ,
            "zdroj": vlak.zdroj,
            "istota": vlak.istota,
        }

    def get_temporalny_prehled(self) -> Dict[str, Any]:
        "Vrátenie prehľadu celého časového modelu."

        return {
            "počet_udalostí": len(self.temporalny_model.udalosti),
            "počet_spojení": len(self.temporalny_model.spojenia),
            "udalosti": {k: {"popis": v.popis, "čas": v.čas_známka, "istota": v.istota, "typ": v.typ} for k, v in self.temporalny_model.udalosti.items()},
            "spojenia": {k: {"typ": v.typ, "istota": v.istota, "popis": v.popis} for k, v in self.temporalny_model.spojenia.items()},
        }

    def get_história_operácií(self) -> list[Dict[str, Any]]:
        "Vrátenie histórie operácií."
        with self._lock:
            return list(self._história_operácií)