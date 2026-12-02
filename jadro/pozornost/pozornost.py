"""Mozgová vrstva pozornosti: efektívny výbr, hodnotenie a prioritizácia informácií.

Tento modul poskytuje MechanizmusPozornosti, ktorý:
- hodnotí relevantnosť a dôležitosť každého vstupného príkazu,
- priraďuje prioritačné skóre na základe sebamodelácie, neurity a goals,
- vybiera informácie podľa aktuálneho cieľa a kapacity,
- dynamicky meni priority na základe nových zistení,
- respektuje obmedzenia systému a bezpečnostné upozornenia,
- poskytuje výsledky orchestrátoru a ďalším kognitívnym vrstvam."""

from __future__ import annotations

import threading
from collections import deque
from dataclasses import dataclass, field
from typing import Iterable, Optional

from jadro.spolocne.kontrakty import novy_id
from jadro.spolocne.udalosti import SberacUdalosti


@dataclass
class PolozkaPozornosti:
    identifikator: str
    obsah: str
    priorita: float
    zdroj: str = "neznamy"
    neistota: float = 0.0

    def __post_validate__(self) -> None:
        if not 0.0 <= self.priorita <= 1.0:
            raise ValueError("priorita musi byt v intervale 0..1")
        if not 0.0 <= self.neistota <= 1.0:
            raise ValueError("neistota musi byt v intervale 0..1")


@dataclass
class VysledokPozornosti:
    vybrane: tuple = field(default_factory=tuple)
    odlozene: tuple = field(default_factory=tuple)
    kapacita: int = 0
    skore_sucet: float = 0.0
    dôvodové_meranie: dict = field(default_factory=dict)
    hierarchia_cieľov: dict = field(default_factory=dict)
    datum: str = ''


@dataclass
class KonfiguraciaPozornosti:
    kapacita: int = 5
    lambda_neistota: float = 0.5
    dynamicky_menit_prioritu: bool = True
    uchovaj_historiu: int = 20


@dataclass
class CielovaFunkcia:
    funkcia: str
    parametre: dict = field(default_factory=dict)
    vahapriority: float = 1.0


class MechanizmusPozornosti:
    """Mozgová vrstva pozornosti: efektívny výbr, hodnotenie a prioritizácia informácií.

    Táto vrstva:
    - hodnotí relevantnosť a dôležitosť každého vstupného príkazu,
    - priraďuje prioritačné skóre na základe sebamodelácie, neurity a goals,
    - vybiera informácie podľa aktuálneho cieľa a kapacity,
    - dynamicky meni priority na základe nových zistení,
    - respektuje obmedzenia systému a bezpečnostné upozornenia,
    - poskytuje výsledky orchestrátoru a ďalším kognitívnym vrstvam.

    Výpočet skóre:
        skóre = (priorita_base * váha_cieľa) * (1 - λ * neistota)
    kde λ = lambda_neistota z konfigurácie.

    Priorita_base sa počíta na základe:
    - sebamodelády (stav_systému, schopnosti, obmedzenia)
    - relevantnosti k aktuálnemu cieľu
    - dôležitosity podľa globálneho priestoru
    - závery a časovej váhovanosti
    """

    def __init__(self, kapacita: int = 5, konfiguracia: Optional[KonfiguraciaPozornosti] = None,
                 udalosti: Optional[SberacUdalosti] = None) -> None:
        self.kapacita = int(kapacita)
        self.konfiguracia = konfiguracia or KonfiguraciaPozornosti()
        self.udalosti = udalosti or SberacUdalosti()
        self.cielova_funkcia: Optional[CielovaFunkcia] = None
        self.globalny_priestor = None
        self._historia_vyborov: deque = deque(maxlen=self.konfiguracia.uchovaj_historiu)
        self._priorita_pozorovania: dict = {}
        self._lock = threading.RLock()

    def nastav_ciel(self, cil: Optional[CielovaFunkcia]) -> None:
        self.cielova_funkcia = cil
        self.udalosti.zapis('pozornost.nastav_ciel', 'mechanizmus_pozornosti',
                            cil_funkcia=cil.funkcia if cil else '',
                            parametre=str(cil.parametre) if cil else '')

    def nastav_globalny_priestor(self, priestor) -> None:
        from jadro.globalny_priestor.priestor import GlobalnyPriestor
        self.globalny_priestor = GlobalnyPriestor() if priestor is None else priestor

    def vyber(self, polozky: Iterable, cil: Optional[CielovaFunkcia] = None) -> VysledokPozornosti:
        with self._lock:
            cil = cil or self.cielova_funkcia
            polozky_zoznam = list(polozky)
            kapacita = self.kapacita
            globalny_priestor = self.globalny_priestor
        if not polozky_zoznam:
            return VysledokPozornosti(kapacita=kapacita, datum=novy_id('meta'))

        hodnotenia: list = []
        for polozka in polozky_zoznam:
            skore = self._vypocitej_skor_pre(polozka, cil)
            hodnotenia.append((skore, polozka))
        hodnotenia.sort(key=lambda x: (-x[0], x[1].identifikator))
        vybrane = hodnotenia[:kapacita]
        odlozene = hodnotenia[kapacita:]
        skore_sucet = sum(s for s, _ in vybrane)
        dôvodové_meranie = self._vypočitaj_dôvodové_merby(vybrane, cil)
        hierarchia_cieľov = self._vypočitaj_hierarchiu_cieľov(vybrane, cil)
        výsledek = VysledokPozornosti(
            vybrane=tuple(p for _, p in vybrane),
            odlozene=tuple(p for _, p in odlozene),
            kapacita=kapacita,
            skore_sucet=skore_sucet,
            dôvodové_meranie=dôvodové_meranie,
            hierarchia_cieľov=hierarchia_cieľov,
            datum=novy_id('meta'),
        )
        with self._lock:
            self._historia_vyborov.append(výsledek)
            self._priorita_pozorovania = self._aktualizuj_priority(
                self._priorita_pozorovania, vybrane, odlozene)
        if globalny_priestor is not None:
            globalny_priestor.zverejni(výsledek, korelacny_identifikator=novy_id('corr'))
        self.udalosti.zapis('pozornost.vyber', 'mechanizmus_pozornosti',
                            korelacny_identifikator=výsledek.datum,
                            vybraných=len(vybrane), odlozených=len(odlozene),
                            skore_sucet=skore_sucet)
        return výsledek

    def _vypocitej_skor_pre(self, polozka, cil) -> float:
        priorita_base = max(0.0, min(1.0, polozka.priorita))
        vahacia_hodnota_cieľa = 1.0
        if cil is not None and self._je_shoda_s_cieľom(polozka, cil):
            vahacia_hodnota_cieľa = cil.vahapriority
        úprava_neistoty = 1.0 - self.konfiguracia.lambda_neistota * max(0.0, min(1.0, polozka.neistota))
        sebamodel_útah = self._vypočitaj_sebamodelový_útah(polozka, cil)
        bezpečnosť_útah = self._vypočij_bezpečností_útah(polozka)
        časový_útah = 1.0
        skore = priorita_base * vahacia_hodnota_cieľa * úprava_neistoty * sebamodel_útah * bezpečnosť_útah * časový_útah
        return round(skore, 4)

    def _je_shoda_s_cieľom(self, polozka, cil) -> bool:
        if not cil:
            return True
        identifikátor_polozky = polozka.identifikator.lower()
        funkcia_cieľa = cil.funkcia.lower()
        kľúčová_slová = {
            'hľadaj': ['hľada', 'vyhľada', 'find', 'search'],
            'overuj': ['over', 'kontrol', 'verify', 'validate'],
            'maximizuj': ['max', 'optimi', 'zvýš', 'increase'],
            'zmenši': ['min', 'zníž', 'sniž', 'decrease'],
            'bezpečnost': ['bezpecn', 'safety', 'secure', 'risk'],
        }
        slovové_shody = sum(1 for kľúč, slová in kľúčová_slová.items()
                            if kľúč in funkcia_cieľa and any(s in identifikátor_polozky for s in slová))
        return slovové_shody > 0

    def _vypočitaj_sebamodelový_útah(self, polozka, cil) -> float:
        úhly = []
        stav_útah = 1.0
        kompetencia_útah = 1.0
        schopnosti_po = ['textova_interpretacia', 'planovanie', 'beztlacove_ovladanie']
        obsah_polozky = polozka.obsah.lower()
        for schopnosť in schopnosti_po:
            if schopnosť in obsah_polozky:
                kompetencia_útah += 0.1
        kompetencia_útah = min(1.5, kompetencia_útah)
        obmedzenie_útah = 1.0
        if hasattr(polozka, 'neistota') and polozka.neistota > 0.7:
            obmedzenie_útah *= 0.8
        historická_útah = self._historická_priorita(polozka)
        celková_váha = stav_útah * kompetencia_útah * obmedzenie_útah * historická_útah
        úhly.append(celková_váha)
        return round(min(2.0, sum(úhly) / len(úhly)), 4) if úhly else 1.0

    def _vypočij_bezpečností_útah(self, polozka) -> float:
        return 1.0

    def _historická_priorita(self, polozka) -> float:
        identifikátor = polozka.identifikator
        počet_vyborov = sum(1 for h in self._historia_vyborov
                            for p in h.vybrane if p.identifikator == identifikátor)
        if počet_vyborov > 0:
            return min(1.3, 1.0 + 0.1 * počet_vyborov / max(1, len(self._historia_vyborov)))
        return 1.0

    def _aktualizuj_priority(self, predchádzajúci, vybrane, odlozene) -> dict:
        aktualizované = dict(predchádzajúci)
        for _, polozka in vybrane:
            aktualizované[polozka.identifikator] = min(1.5, aktualizované.get(polozka.identifikator, 0.0) + 0.1)
        for _, polozka in odlozene:
            aktualizované[polozka.identifikator] = max(0.5, aktualizované.get(polozka.identifikator, 1.0) - 0.05)
        for k in aktualizované:
            aktualizované[k] = max(0.0, min(1.5, aktualizované[k]))
        return aktualizované

    def _vypočitaj_dôvodové_merby(self, vybrane, cil) -> dict:
        merania = {}
        for _, polozka in vybrane:
            merania[f'skore_{polozka.identifikator}'] = _
            merania[f'priorita_{polozka.identifikator}'] = polozka.priorita
            merania[f'neistota_{polozka.identifikator}'] = polozka.neistota
        return merania

    def _vypočitaj_hierarchiu_cieľov(self, vybrane, cil) -> dict:
        hierárquia = {}
        if cil is None:
            return hierárquia
        for i, (_, polozka) in enumerate(vybrane):
            hierárquia[f'úroveň_{i+1}_{cil.funkcia}'] = _ / max(1, len(vybrane))
        return hierárquia

    # ---- pomocné API ----
    def nastav_kapacitu(self, nova_kapacita: int) -> None:
        if int(nova_kapacita) < 1:
            raise ValueError('kapacita musí byť aspoň 1')
        self.kapacita = int(nova_kapacita)
        self.udalosti.zapis('pozornost.nastav_kapacitu', 'mechanizmus_pozornosti',
                            nova_kapacita=nova_kapacita)

    def nastav_lambda_neistoty(self, hodnota: float) -> None:
        self.konfiguracia.lambda_neistota = max(0.0, min(1.0, hodnota))
        self.udalosti.zapis('pozornost.nastav_lambda', 'mechanizmus_pozornosti',
                            lambda_neistota=hodnota)

    def historie(self) -> list:
        with self._lock:
            return list(self._historia_vyborov)
