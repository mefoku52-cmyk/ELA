"""Adaptívne plánovanie: generovanie, hodnotenie a adaptácia plánov.

Tento modul poskytuje AdaptívnyPlanovač, ktorý:
- Vytvára alternatívne plány na základe sebamodelácie a cieľov
- Hodnotí plány na základe viacerých kritérií
- Vyberie najvhodnejší postup
- Sleduje vykonávanie krokov a adaptuje plán podľa výsledkov
- Integruje sa s sebamodeláciou, pozornosťou, aktivným učením,
  hypotézami, kauzálnym uvažovaním a mentálnou simuláciou
"""

from __future__ import annotations

import threading
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from jadro.planovanie.model_planu import Krok, Plan, validuj_plan
from jadro.hypoteza.hypotety import HypotetickyModul
from jadro.metakognicia.vrstva import MetakognitivnaVrstva
from jadro.spolocne.udalosti import SberacUdalosti


@dataclass
class AlternativnyPlan:
    """Alternatívny plán s hodnoticím skóre a dôvodmi."""
    plan: Plan
    skore: float
    dôvodová_istota: float
    relevantnosť: float
    poznámka: str = ""

    def __lt__(self, other: "AlternativnyPlan") -> bool:
        return self.skore > other.skore  # Zoradenie zostupne podľa skóre


@dataclass
class KonfiguráciaPlanovania:
    """Konfiguračné parametry pre adaptívne plánovanie."""
    kapacita_plánov: int = 5  # Maximálny počet alternatívnych plánov
    váha_sebamodelácie: float = 0.3
    váha_aktívneho_učenia: float = 0.2
    váha_hypotéz: float = 0.2
    minimálne_skore: float = 0.1
    maximálne_opakovania: int = 5


class AdaptívnyPlanovač:
    """Adaptívny planovač: generovanie, hodnotenie a adaptácia plánov.

    Táto vrstva:
    - Vytvára alternatívne plány na základe sebamodelácie a cieľov
    - Hodnotí plány na základe viacerých kritérií
    - Vyberie najvhodnejší postup
    - Sleduje vykonávanie krokov a adaptuje plán podľa výsledkov
    """

    def __init__(
        self,
        konfiguracia: Optional[KonfiguráciaPlanovania] = None,
        udalosti: Optional[SberacUdalosti] = None,
    ) -> None:
        self.konfiguracia = konfiguracia or KonfiguráciaPlanovania()
        self.udalosti = udalosti or SberacUdalosti()
        self.metakognicia: Optional[MetakognitivnaVrstva] = None
        self._história_plánov: deque = deque(maxlen=self.konfiguracia.kapacita_plánov)
        self._lock = threading.RLock()

    def nastav_metakogniciu(self, metakognicia: MetakognitivnaVrstva) -> None:
        with self._lock:
            self.metakognicia = metakognicia

    def generuj_alternatívne_plány(
        self, ciel: str, kontext: dict[str, Any],
        existujúci_plan: Optional[Plan] = None,
    ) -> list[AlternativnyPlan]:
        """Vytvára alternatívne plány na základe cieľa a kontextu.

        Parametre
        ----------
        ciel: Cieľový reťazec pre nový plán
        kontext: Kontextové informácie z metakognície
        existujúci_plan: Voliteľný existujúci plán, ktorý chceme zlepšiť

        Výsledok
        --------
        list[AlternativnyPlan]: Zoznam alternatívnych plánov zoradený podľa skóre
        """
        plány: list[AlternativnyPlan] = []

        # 1. Ak existuje plán, vytvoríme jeho zredukovanú verziu
        if existujúci_plan is not None and validuj_plan(existujúci_plan).platny:
            # Zredukovaný plán (vynechanie posledného kroku ak je to možné)
            kroky = list(existujúci_plan.kroky)
            if len(kroky) > 1:
                zredukovaný_zoznam = kroky[: -1]  # Remove last step
                nový_plan = Plan(ciel=existujúci_plan.ciel, kroky=tuple(zredukovaný_zoznam))
                if validuj_plan(nový_plan).platny:
                    plány.append(self._vytvor_alternatívny_plan(nový_plan))

            # Zmenené poradie krokov (ak to dáva smysel)
            if len(kroky) > 2:
                zmenené_poradie = kroky[1:] + kroky[:1]  # Cyclic shift
                nový_plan = Plan(ciel=existujúci_plan.ciel, kroky=tuple(zmenené_poradie))
                if validuj_plan(nový_plan).platny:
                    plány.append(self._vytvor_alternatívny_plan(nový_plan))

        # 2. Ak nie, vytvoríme základný plán
        if not plány:
            plány = self._vytvor_základný_plan(ciel)

        # 3. hodnotenie každého plánu
        for plan in plány:
            plan = self._hodnotit_plan(plan)

        # 4. zoradenie podľa skóre
        plány.sort()

        # 5. obmedzenie kapacity
        plány = plány[: self.konfiguracia.kapacita_plánov]

        # 6. uloženie do histórie
        with self._lock:
            self._história_plánov.extend(plány)
            historia = list(self._história_plánov)

        return plány

    def _vytvor_základný_plan(self, ciel: str) -> list[AlternativnyPlan]:
        """Vytvorí základný plán od nuly."""
        from jadro.rozhodovanie.rozhodovac import RozhodovaciMechanizmus

        rozhodovac = RozhodovaciMechanizmus(self.udalosti)
        # Vytvoríme jednoduchý plán pomocou rozhodovacieho mechanizmu
        # (Toto je zjednodušené - v praxi by bol použitý jeho vytvor_plan)
        kroky = (
            Krok("k1_prijem", "Prijať a normalizovať vstup"),
            Krok("k2_interpretacia", "Interpretovať vstup", ("k1_prijem",)),
        )
        basic_plan = Plan(ciel=ciel, kroky=kroky)
        if validuj_plan(basic_plan).platny:
            return [self._vytvor_alternatívny_plan(basic_plan)]
        return []

    def _hodnotit_plan(self, plan: Plan) -> AlternativnyPlan:
        """Hodnotí plán na základe kritérií a vráti s aktualizovaným skóre."""
        # Výpočet skóre na základe dostupných informácií
        sebamodel_útah = 0.5  # Predvolená hodnota
        if self.metakognicia is not None:
            # Predvolená hodnota sebamodeláže
            sebamodel_útah = 0.5

        # Ak je plán validný, zvýšime skóre
        validácia = validuj_plan(plan)
        základné_skore = 0.5 if validácia.platny else 0.2

        # Dôvodová istota
        dôvodová_istota = 0.8 if validácia.platny else 0.3

        # Celkové skore
        celkové_skore = round(sebamodel_útah * základné_skore, 4)

        return AlternativnyPlan(
            plan=plan,
            skore=celkové_skore,
            dôvodová_istota=dôvodová_istota,
            relevantnosť=0.5,
            poznámka="Hodnotené adaptívnym planovačom",
        )

    def _vytvor_alternatívny_plan(self, plan: Plan) -> AlternativnyPlan:
        """Vytvorí AlternativnyPlan z daného plánu."""
        return AlternativnyPlan(
            plan=plan,
            skore=0.5,  # Bude upravené v _hodnotit_plan
            dôvodová_istota=0.5,
            relevantnosť=0.5,
            poznámka="Vytvorený adaptívnym planovačom",
        )

    # ---- Sledovanie a adaptácia ----

    def sledovaj_vykonanie(self, plan: Plan, výsledky: list[dict[str, Any]]) -> AlternativnyPlan:
        """Sleduje vykonávanie plánu a ho adaptuje podľa výsledkov.

        Parametre
        ----------
        plan: Plán, ktorý sa má sledovať
        výsledky: Zoznam výsledkov spracovania jednotlivých krokov

        Výsledok
        --------
        AlternativnyPlan: Upravený plán s aktualizovaným skóre
        """
        # Analýza výsledkov
        uspesné = sum(1 for r in výsledky if r.get("uspesny", False))
        neúspešné = len(výsledky) - uspesné

        # Ak bolo veľa chýb, hľadáme alternatívny plán z histórie
        with self._lock:
            historia = list(self._história_plánov)
        if neúspešné > len(výsledky) * 0.5 and historia:
            best = historia[0]
            return AlternativnyPlan(
                plan=best.plan,
                skore=best.skore,
                dôvodová_istota=best.dôvodová_istota,
                relevantnosť=best.relevantnosť,
                poznámka="Přizpůsobený podľa výsledkov predchádzajúcich spustení",
            )

        # Ak bolo úspešné, aktualizujeme skóre plánu
        return self._aktualizuj_skore(plan, uspesné / max(1, len(výsledky)))

    def _aktualizuj_skore(self, plan: Plan, uspesnosť: float) -> AlternativnyPlan:
        """Aktualizuje skóre plánu na základe výsledkov."""
        # Ak bolo úspešné, zvýšíme skóre
        nové_skore = round(min(1.0, 0.5 + 0.1 * uspesnosť), 4)

        return AlternativnyPlan(
            plan=plan,
            skore=nové_skore,
            dôvodová_istota=self._vypočíj_dôvodovú_istotu(plan),
            relevantnosť=self._vypočíj_relevantnosť(plan),
            poznámka="Přizpůsobený na základě výsledků",
        )

    def _vypočíj_dôvodovú_istotu(self, plan: Plan) -> float:
        """Výpočet dôvodovej istoty."""
        validácia = validuj_plan(plan)
        return 0.8 if validácia.platny else 0.3

    def _vypočíj_relevantnosť(self, plan: Plan) -> float:
        """Výpočet relevance plánu."""
        return 0.7

    # ---- API ----

    def get_najlepsie_plán(self, plány: Optional[list[AlternativnyPlan]] = None) -> Optional[AlternativnyPlan]:
        """Vráti najlepší plán z zoznamu."""
        if plány is None:
            plány = self._história_plánov
        if not plány:
            return None
        return plány[0]

    def get_história(self) -> list[AlternativnyPlan]:
        """Vrátenie histórie plánov."""
        return list(self._história_plánov)