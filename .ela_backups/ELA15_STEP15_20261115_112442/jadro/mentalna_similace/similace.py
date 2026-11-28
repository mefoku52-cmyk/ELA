"""Mentálna simulácia: internej modelovania scenarov a predpovedí výsledkov.

Tento modul poskytuje schopnosť:
- Spúšťať interné scenare na základe sebamodelácie
- Predpovedať výsledky rôznych rozhodnutí
- Otestovať si potenciálne dôsledky pred skutočnou akciou
- Integruje sa s kauzálnym modulem na modelovanie príčina-dùsledkov

Kľúčové charakteristiky:
- Scenárny spúšťanec: spúšťa simuláciu s danými parametrami
- Výsledková predpoveda: vráti predpoklady o budúcom stave
- Porovnanie scénárov: srovnáva viacero možností
- Integracia s sebamodeláciou: využíva stav systému a schopnosti
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from jadro.spolocne.udalosti import SberacUdalosti
from jadro.hypoteza.hypotety import HypotetickyVysledok, HypotetickyModul
from jadro.kauzalne.kauzalne import KauzálnyModel, KauzálnyUzol, KauzálnaHran, KauzálnyModul
from jadro.pozornost.pozornost import CielovaFunkcia

from jadro.hypoteza.hypotety import HypotetickyVysledok, HypotetickyModul
from jadro.kauzalne.kauzalne import KauzálnyModel, KauzálnyUzol, KauzálnaHran, KauzálnyModul
from jadro.pozornost.pozornost import CielovaFunkcia


@dataclass
class SimulacnyScenario:
    """Scenár na mentálnu simuláciu."""
    identifikator: str
    popis: str
    vstupné_parametre: dict[str, Any] = field(default_factory=dict)
    predpokladané_výsledky: dict[str, float] = field(default_factory=dict)
    skóre: float = 0.0
    pravdepodobnosť: float = 1.0


@dataclass
class SimulacnyVysledok:
    """Výsledok mentálnej simulácie."""
    scenar_identifikator: str
    vysledok_obsah: str
    istota_predpovede: float
    dôvodová_istota: float
    skóre_quality: float
    krok_po_kroku: list = field(default_factory=list)


@dataclass
class KonfiguraciaSimulacie:
    """Konfiguračné parametry pre mentálnu simuláciu."""
    max_scenarov: int = 10
    horizon_dlzka: int = 7  # kroky predpovede
    lambda_neistota: float = 0.5
    zapnúť_kauzálny_model: bool = True


class MentalnaSimulacia:
    """Mentálna simulácia: internej modelovania scenarov a predpovedí výsledkov.

    Táto vrstva:
    - Spúšťa interné scenare na základe sebamodelácie
    - Predpoveda výsledky rôznych rozhodnutí
    - Otestuje si potenciálne dôsledky pred skutočnou akciou
    - Integruje sa s kauzálnym modulem na modelovanie príčina-dùsledkov

    Výpočet predpovede:
        skóre = priorita * (1 - λ * neistota) * kauzálna_sila
    kde λ = lambda_neistota z konfigurácie a kauzálna_sila vychádza z kauzálneho grafu.
    """

    def __init__(
        self,
        konfiguracia: Optional[KonfiguraciaSimulacie] = None,
        udalosti: Optional[SberacUdalosti] = None,
    ) -> None:
        self.konfiguracia = konfiguracia or KonfiguraciaSimulacie()
        self.udalosti = udalosti or SberacUdalosti()
        self.kauzálny_model: Optional[KauzálnyModel] = None
        self.hypoteticky_modul: Optional[HypotetickyModul] = None
        self._história_simulácií: deque = deque(maxlen=self.konfiguracia.max_scenarov)
        self._aktuálny_scénar: Optional[SimulacnyScenario] = None

    def nastav_kauzálny_model(self, model: KauzálnyModel) -> None:
        "Nastavenie kauzálneho modelu pre simuláciu."
        self.kauzálny_model = model

    def nastav_hypoteticky_modul(self, modul: HypotetickyModul) -> None:
        "Nastavenie hypotetického modulu pre generovanie candidate."
        self.hypoteticky_modul = modul

    def spust_simuláciu(
        self, scenar_identifikator: str, vstupné_parametre: dict[str, Any],
        cil: Optional[CielovaFunkcia] = None,
    ) -> SimulacnyVysledok:
        "Spustí mentálnu simuláciu s daným scenarom a vstupmi."

        # Vytvorenie scenara
        scenar = SimulacnyScenario(
            identifikator=scenar_identifikator,
            popis=f"Simulácia: {scenar_identifikator}",
            vstupné_parametre=vstupné_parametre,
        )

        # Základné parametre z sebamodelácie
        priorita = vstupné_parametre.get("priorita", 0.5)
        neistota = vstupné_parametre.get("neistota", 0.5)
        poziadovany_horison = vstupné_parametre.get(
            "horison_krokov", self.konfiguracia.horizon_dlzka
        )
        if (
            isinstance(poziadovany_horison, bool)
            or not isinstance(poziadovany_horison, int)
            or poziadovany_horison < 1
        ):
            raise ValueError("horison_krokov musí byť celé kladné číslo")
        konfiguracny_limit = self.konfiguracia.horizon_dlzka
        if isinstance(konfiguracny_limit, bool) or not isinstance(konfiguracny_limit, int):
            raise ValueError("horizon_dlzka v konfigurácii musí byť celé číslo")
        efektivny_horison = min(poziadovany_horison, max(0, konfiguracny_limit), 5)

        # Výpočet skóre na základe konfigurácie
        úprava_neistoty = 1.0 - self.konfiguracia.lambda_neistota * max(
            0.0, min(1.0, neistota)
        )

        # Kauzálna sila ak je k dispozícii
        kauzálna_sila = 1.0
        if self.kauzálny_model is not None and self.konfiguracia.zapnúť_kauzálny_model:
            # Simple: use average edge strength if available
            if self.kauzálny_model.hrany:
                kauzálna_sila = sum(h.sila for h in self.kauzálny_model.hrany.values()) / max(
                    1, len(self.kauzálny_model.hrany)
                )
            else:
                kauzálna_sila = 1.0

        # Konečné skóre predpovede
        skóre = priorita * úprava_neistoty * kauzálna_sila
        skóre = round(min(1.0, max(0.0, skóre)), 4)

        # Predpokladané výsledky (zjednodušené)
        predpokladané_výsledky = {
            "istota": round(max(0.0, min(1.0, 1.0 - neistota * 0.8)), 4),
            "úspešnosť": round(max(0.0, min(1.0, priorita * 0.9)), 4),
            "neistota": round(neistota, 4),
        }

        # Krok po kroku (zjednodušené)
        krok_po_kroku = []
        for i in range(efektivny_horison):
            krok_po_kroku.append({
                "krok": i + 1,
                "akcia": "monitor",
                "stav": "active",
                "odhad_istoty": round(max(0.0, min(1.0, 1.0 - (neistota * (1 - i * 0.1)))), 4),
            })

        # Vytvorenie výsledku
        výsledek = SimulacnyVysledok(
            scenar_identifikator=scenar_identifikator,
            vysledok_obsah=f"Predpovedané výsledky pre scenar {scenar_identifikator}",
            istota_predpovede=predpokladané_výsledky["istota"],
            dôvodová_istota=predpokladané_výsledky["úspešnosť"],
            skóre_quality=skóre,
            krok_po_kroku=krok_po_kroku,
        )

        # Uloženie do histórie
        self._história_simulácií.append(výsledek)
        self._aktuálny_scénar = scenar

        return výsledek

    def porovnaj_scénáre(self, scenare: list[SimulacnyScenario]) -> Optional[SimulacnyScenario]:
        "Porovná viacero scénárov a vráti najlepší."

        if not scénáre:
            return None

        # Seřadenie podľa skóre (ak sú k dispozícii)
        if all(s.skóre for s in scénáre):
            scénáre.sort(key=lambda s: s.skóre, reverse=True)
            return scénáre[0]

        # Ak skóre nie sú k dispozícii, použijeme odhad na základe istoty
        best = scénáre[0]
        for s in scénáre[1:]:
            # Simple comparison based on scenario description length and parameters
            if len(s.vstupné_parametre) > len(best.vstupné_parametre):
                best = s

        return best

    def get_história(self) -> list[SimulacnyVysledok]:
        "Vrátenie histórie posledných simulácií."
        return list(self._história_simulácií)

    def reset(self) -> None:
        "Resetuje stav simulácie."
        self._história_simulácií.clear()
        self._aktuálny_scénar = None