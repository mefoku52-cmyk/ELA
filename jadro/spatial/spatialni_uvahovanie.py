"""Spatial Intelligence: priestorove uvažovanie a spracovanie priestorových vzťahov.

Tento modul poskytuje SpatialnyUvahovanie, ktoré:
- Representuje objekty a ich priestorové vlastnosti
- Spravuje vzájomnú polohu objektov a vzdialenosti
- Udržiava priestorové vzťahy a smerovanie
- Spracováva pohyb a zmenu polohy v čase
- Modeluje priestorové vzťahy medzi udalosťami
- Representuje prostredie a jeho štruktúry
- Poskytuje priestorovú pamäť
- Odhaduje polohu pri neistých alebo neúplných vstupoch
- Predikuje priestorové zmeny
- Integruje sa s mentálnou simuláciou pohybu a priestorových situácií
- Prepája priestorové a temporálne uvažovanie

Kľúčové charakteristiky:
- Objektová reprezentácia s priestorovými atribútmi (pozícia, orientácia, dimenzie)
- Priestorové vzťahy medzi objekmi (smer, vzdialenosť, smerovanie)
- Globálne priestorové rámce a súradnicové systémy
- Incremental aktualizácia znalostí o priestore
- Integrovanie s existujúcimi kognitívnymi vrstvami
- Slovenské názvy a dokumentácia v sláde s existujúcou architektúrou

Triedy:
- PriestorovyObjekt: Záznam o objekte s priestorovými atribútmi
- PriestorovyVzťah: Vzťah medzi dvoma objektmi
- PriestorovyRamek: Súradnicový systém a rámec priestoru
- PriestorovýModel: Celkový priestorový model systému
- SpatialnyUvahovanie: Hlavný modul priestorového uvažovania
"""

from __future__ import annotations

import math
import threading
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple, Union

from jadro.kauzalne.kauzalne import KauzálnyModul

from jadro.metakognicia.vrstva import MetakognitivnaVrstva
from jadro.planning.adaptivne_planovanie import AdaptívnyPlanovač
from jadro.temporal.temporal_uvahovanie import TemporalnyVlak
from jadro.spolocne.udalosti import SberacUdalosti


@dataclass
class PriestorovyObjekt:
    """Záznam o objekte s priestorovými atribútmi."""
    identifikátor: str
    popis: str
    typ: str = "fyzický"
    pozícia: Tuple[float, float, float] = (0.0, 0.0, 0.0)
    orientácia: Tuple[float, float, float] = (0.0, 0.0, 0.0)
    dimenzie: Tuple[float, float, float] = (1.0, 1.0, 1.0)
    masa: float = 1.0
    pevnosť: float = 1.0
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class PriestorovyVzťah:
    """Vzťah medzi dvoma priestorovými objekmi."""
    identifikátor: str
    zdroj_identifikátor: str
    cieľ_identifikátor: str
    typ_vzťahu: str = "vzdialenosť"
    vzdialenosť: Optional[float] = None
    smer: Optional[Tuple[float, float, float]] = None
    relatívna_orientácia: float = 0.0
    istota: float = 1.0
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class PriestorovyRamek:
    """Súradnicový systém a rámec priestoru."""
    identifikátor: str
    meno: str = "obecný"
    origo: Tuple[float, float, float] = (0.0, 0.0, 0.0)
    rozsah: Tuple[float, float, float] = (100.0, 100.0, 100.0)
    typ: str = "euklidovský"


@dataclass
class PriestorovýModel:
    """Celkový priestorový model systému."""
    objekty: dict[str, PriestorovyObjekt] = field(default_factory=dict)
    vzťahy: dict[str, PriestorovyVzťah] = field(default_factory=dict)
    rámce: dict[str, PriestorovyRamek] = field(default_factory=dict)
    aktuálny_cas: float = 0.0
    časová_škála: float = 1.0
    pozorovateľ: Optional[str] = None


class SpatialnyUvahovanie:
    """Hlavný modul priestorového uvažovania.

    Táto vrstva:
    - Representuje objekty a ich priestorové vlastnosti
    - Spravuje vzájomnú polohu objektov a vzdialenosti
    - Udržiava priestorové vzťahy a smerovanie
    - Spracováva pohyb a zmenu polohy v čase
    - Modeluje priestorové vzťahy medzi udalosťami
    - Representuje prostredie a jeho štruktúry
    - Poskytuje priestorovú pamäť
    - Odhaduje polohu pri neistých alebo neúplných vstupoch
    - Predikuje priestorové zmeny
    - Integruje sa s mentálnou simuláciou pohybu a priestorových situácií
    - Prepája priestorové a temporálne uvažovanie

    Vzťah s existujúcimi modulmi:
    - Integruje s temporálnym uvažovaním (časové značky udalostí)
    - Spája s kauzálnym uvažovaním (pričinné priestorové zmeny)
    - Spájame s mentálnou simuláciou (scenáre pohybu)
    - Spájame s pozornosťou (zameranie na objekty)
    - Spájame s modelom sveta (globálny priestor)
    - Spájame s pamäťou (uznané priestorové vzťahy)
    - Spájame s hypotézami (alternatívne priestorové interpretácie)
    - Spájame s plánovaním a rozhodovaním (cestovanie, umiestnenie)
    - Spájame s orchestrátorom (spracovanie požiadaviek)
    - Rozlíšuje časové závery medzi zaznamenanou udalosťou, odvodeným záverom a predpoveďou
    """

    def __init__(
        self,
        kauzálny_modul: Optional[KauzálnyModul] = None,
        mentálna_simulácia: Optional[Any] = None,
        episodická_pamäť: Optional[Any] = None,
        pozornost: Optional[Any] = None,
        adaptívny_planovač: Optional[AdaptívnyPlanovač] = None,
        globálny_priestor: Optional[Any] = None,
        jazyková_inteligencia: Optional[Any] = None,
    ) -> None:
        self.kauzálny_modul = kauzálny_modul
        self.mentálna_simulácia = mentálna_simulácia
        self.episodická_pamäť = episodická_pamäť
        self.pozornost = pozornost
        self.adaptívny_planovač = adaptívny_planovač
        self.globálny_priestor = globálny_priestor
        self.jazyková_inteligencia = jazyková_inteligencia
        self.priestorový_model = PriestorovýModel()
        self._história_operácií: deque = deque(maxlen=50)
        # Pozorované polohy s časom; najviac 20 vzoriek na objekt.
        self._pohybove_vzorky: dict[str, list[tuple[float, Tuple[float, float, float]]]] = {}
        # Konečný auditný register: predikcie sa nemenia na "pravdu" bez merania.
        self._história_predikcií: list[dict[str, Any]] = []
        self._poradie_predikcie = 0
        self._lock = threading.RLock()

    def pridej_objekt(
        self,
        identifikátor: str,
        popis: str,
        typ: str = "fyzický",
        pozícia: Optional[Tuple[float, float, float]] = None,
        orientácia: Optional[Tuple[float, float, float]] = None,
        dimenzie: Optional[Tuple[float, float, float]] = None,
        masa: float = 1.0,
        pevnosť: float = 1.0,
        čas: Optional[float] = None,
    ) -> PriestorovyObjekt:
        "Pridanie nového objektu do priestorového modelu."

        objekt = PriestorovyObjekt(
            identifikátor=identifikátor,
            popis=popis,
            typ=typ,
            pozícia=pozícia or (0.0, 0.0, 0.0),
            orientácia=orientácia or (0.0, 0.0, 0.0),
            dimenzie=dimenzie or (1.0, 1.0, 1.0),
            masa=masa,
            pevnosť=pevnosť,
        )

        with self._lock:
            self.priestorový_model.objekty[identifikátor] = objekt
            self._zaznamenaj_pohybovu_vzorku(identifikátor, objekt.pozícia, čas)
            self._história_operácií.append({
                "typ": "pridaj_objekt",
                "identifikátor": identifikátor,
                "popis": popis,
            })
        return objekt

    def _zaznamenaj_pohybovu_vzorku(
        self,
        identifikátor: str,
        pozícia: Tuple[float, float, float],
        čas: Optional[float],
    ) -> bool:
        """Uloží iba konečnú, časovo zoradenú pozorovanú polohu."""
        if čas is None:
            return False
        try:
            t = float(čas)
            xyz = tuple(float(v) for v in pozícia)
        except (TypeError, ValueError):
            return False
        if len(xyz) != 3 or not math.isfinite(t) or not all(math.isfinite(v) for v in xyz):
            return False
        vzorky = self._pohybove_vzorky.setdefault(identifikátor, [])
        if vzorky and t <= vzorky[-1][0]:
            return False
        vzorky.append((t, xyz))
        del vzorky[:-20]
        return True

    def aktualizuj_pozíciu(
        self,
        identifikátor: str,
        nová_pozícia: Tuple[float, float, float],
        čas: Optional[float] = None,
    ) -> Optional[PriestorovyObjekt]:
        "Aktualizácia pozície objektu a výpočet vzťahov."

        with self._lock:
            objekt = self.priestorový_model.objekty.get(identifikátor)
            if objekt is None:
                return None
            stará_pozícia = objekt.pozícia
            if len(nová_pozícia) != 3:
                return None
            try:
                nová_pozícia = tuple(float(v) for v in nová_pozícia)
            except (TypeError, ValueError):
                return None
            if not all(math.isfinite(v) for v in nová_pozícia):
                return None
            objekt.pozícia = nová_pozícia
            vzorka_prijata = self._zaznamenaj_pohybovu_vzorku(identifikátor, nová_pozícia, čas)
            if vzorka_prijata and čas is not None:
                self._vyhodnot_predikcie_pre_pozorovanie(identifikátor, nová_pozícia, float(čas))
            ine_objekty = list(self.priestorový_model.objekty.items())
            existujuce_zdroje = {v.zdroj_identifikátor for v in self.priestorový_model.vzťahy.values()}
        for iný_id, iný_objekt in ine_objekty:
            if iný_id == identifikátor:
                continue
            vzdialenosť = self._vypočítaj_vzdialenosť(stará_pozícia, nová_pozícia)
            if iný_id not in existujuce_zdroje:
                self.nastav_vzťah(
                    zdroj_identifikátor=identifikátor,
                    cieľ_identifikátor=iný_id,
                    typ_vzťahu="vzdialenosť",
                    vzdialenosť=vzdialenosť,
                )
        with self._lock:
            self._história_operácií.append({
                "typ": "aktualizuj_pozíciu",
                "identifikátor": identifikátor,
                "stará_pozícia": stará_pozícia,
                "nová_pozícia": nová_pozícia,
                "čas": čas,
                "časová_vzorka_prijatá": vzorka_prijata,
            })
            objekt = self.priestorový_model.objekty.get(identifikátor)
        return objekt

    def _vypočítaj_vzdialenosť(
        self, pozícia_1: Tuple[float, float, float], pozícia_2: Tuple[float, float, float]
    ) -> float:
        "Vypočíta euklidovskú vzdialenosť medzi dvoma pozíciami."
        return (
            (pozícia_1[0] - pozícia_2[0]) ** 2
            + (pozícia_1[1] - pozícia_2[1]) ** 2
            + (pozícia_1[2] - pozícia_2[2]) ** 2
        ) ** 0.5

    def _vyhodnot_predikcie_pre_pozorovanie(
        self,
        identifikátor_objektu: str,
        skutočná_pozícia: Tuple[float, float, float],
        čas: float,
    ) -> None:
        """Overí iba predikcie toho istého objektu a presne zhodného času."""
        for predikcia in self._história_predikcií:
            if predikcia["stav_overenia"] != "čaká_na_pozorovanie":
                continue
            if predikcia["identifikátor_objektu"] != identifikátor_objektu:
                continue
            if not math.isclose(
                predikcia["čas_predikcie"], čas, rel_tol=0.0, abs_tol=1e-9
            ):
                continue
            očakávaná = predikcia["predpokladaná_pozícia"]
            chyba_osová = tuple(
                skutočná_pozícia[i] - očakávaná[i] for i in range(3)
            )
            chyba = math.sqrt(sum(v * v for v in chyba_osová))
            predikcia.update({
                "stav_overenia": "overená_pozorovaním",
                "skutočná_pozícia": skutočná_pozícia,
                "chyba_osová": chyba_osová,
                "chyba_euklidovská": chyba,
                "zdroj_overenia": "časovo_zhodné_pozorovanie",
            })
            self._história_operácií.append({
                "typ": "vyhodnotenie_priestorovej_predikcie",
                "identifikátor_predikcie": predikcia["identifikátor_predikcie"],
                "identifikátor_objektu": identifikátor_objektu,
                "čas": čas,
                "chyba_euklidovská": chyba,
                "zdroj": "časovo_zhodné_pozorovanie",
            })

    def get_história_predikcií(self) -> list[Dict[str, Any]]:
        """Vráti kópie posledných predikcií a ich stav overenia."""
        with self._lock:
            return [dict(p) for p in self._história_predikcií]

    def nastav_vzťah(
        self,
        zdroj_identifikátor: str,
        cieľ_identifikátor: str,
        typ_vzťahu: str,
        vzdialenosť: Optional[float] = None,
        smer: Optional[Tuple[float, float, float]] = None,
        relatívna_orientácia: float = 0.0,
        istota: float = 1.0,
    ) -> Optional[PriestorovyVzťah]:
        "Nastavenie priestorového vzťahu medzi dvoma objekmi."

        if zdroj_identifikátor not in self.priestorový_model.objekty:
            return None
        if cieľ_identifikátor not in self.priestorový_model.objekty:
            return None

        vzťah = PriestorovyVzťah(
            identifikátor=self._nový_identifikátor("vzťah"),
            zdroj_identifikátor=zdroj_identifikátor,
            cieľ_identifikátor=cieľ_identifikátor,
            typ_vzťahu=typ_vzťahu,
            vzdialenosť=vzdialenosť,
            smer=smer,
            relatívna_orientácia=relatívna_orientácia,
            istota=istota,
        )

        self.priestorový_model.vzťahy[vzťah.identifikátor] = vzťah
        self._história_operácií.append({
            "typ": "nastav_vzťah",
            "identifikátor": vzťah.identifikátor,
            "zdroj": zdroj_identifikátor,
            "cieľ": cieľ_identifikátor,
            "typ_vzťahu": typ_vzťahu,
        })

        return vzťah

    def _nový_identifikátor(self, prefix: str) -> str:
        "Vytvorí nový unikátny identifikátor."
        import time
        return f"{prefix}_{int(time.time() * 1000)}"

    def získaj_vzťah(self, identifikátor: str) -> Optional[PriestorovyVzťah]:
        "Získanie priestorového vzťahu podľa identifikátora."
        return self.priestorový_model.vzťahy.get(identifikátor)

    def zisti_vzťah_medzi(self, identifikátor_1: str, identifikátor_2: str) -> Optional[PriestorovyVzťah]:
        "Zistenie vzťahu medzi dvoma objekmi podľa ich identifikátorov."

        # Hľadanie priamo priradeného vzťahu
        for vzťah in self.priestorový_model.vzťahy.values():
            if (vzťah.zdroj_identifikátor == identifikátor_1 and vzťah.cieľ_identifikátor == identifikátor_2) or \
               (vzťah.zdroj_identifikátor == identifikátor_2 and vzťah.cieľ_identifikátor == identifikátor_1):
                return vzťah

        # Ak neexistuje priamo priradený vzťah, vypočítaj ho na základe pozícií
        objekt_1 = self.priestorový_model.objekty.get(identifikátor_1)
        objekt_2 = self.priestorový_model.objekty.get(identifikátor_2)

        if objekt_1 is None or objekt_2 is None:
            return None

        vzdialenosť = self._vypočítaj_vzdialenosť(objekt_1.pozícia, objekt_2.pozícia)

        # Určíme smer
        smer = None
        if objekt_1.pozícia[0] < objekt_2.pozícia[0]:
            smer = (1.0, 0.0, 0.0)  # Smrúca doprava
        elif objekt_1.pozícia[0] > objekt_2.pozícia[0]:
            smer = (-1.0, 0.0, 0.0)  # Smrúca doľava
        elif objekt_1.pozícia[1] < objekt_2.pozícia[1]:
            smer = (0.0, 1.0, 0.0)  # Smrúca nahor
        elif objekt_1.pozícia[1] > objekt_2.pozícia[1]:
            smer = (0.0, -1.0, 0.0)  # Smrúca dole
        elif objekt_1.pozícia[2] < objekt_2.pozícia[2]:
            smer = (0.0, 0.0, 1.0)  # Smrúca vpred
        elif objekt_1.pozícia[2] > objekt_2.pozícia[2]:
            smer = (0.0, 0.0, -1.0)  # Smrúca dozadu

        return PriestorovyVzťah(
            identifikátor=self._nový_identifikátor("vzťah"),
            zdroj_identifikátor=identifikátor_1,
            cieľ_identifikátor=identifikátor_2,
            typ_vzťahu="vzdialenosť",
            vzdialenosť=vzdialenosť,
            smer=smer,
            istota=0.8,
        )

    def preved_pozíciu_do_rámu(
        self, identifikátor_objektu: str, rámec_identifikátor: str
    ) -> Optional[Tuple[float, float, float]]:
        "Prevedie pozíciu objektu do zadaného rámec priestoru."

        objekt = self.priestorový_model.objekty.get(identifikátor_objektu)
        if objekt is None:
            return None

        rámec = self.priestorový_model.rámce.get(rámec_identifikátor)
        if rámec is None:
            return None

        # Základná premena súradníc (simplifikované)
        prevedené_pozície = (
            (objekt.pozícia[0] - rámec.origo[0]) / rámec.rozsah[0],
            (objekt.pozícia[1] - rámec.origo[1]) / rámec.rozsah[1],
            (objekt.pozícia[2] - rámec.origo[2]) / rámec.rozsah[2],
        )

        return prevedené_pozície

    def nájsť_cestu(
        self, zdroj_identifikátor: str, cieľ_identifikátor: str,
        ignorovať_objekty: Optional[List[str]] = None,
    ) -> Optional[List[Tuple[float, float, float]]]:
        "Nájde cestu medzi zdrojom a cieľom v priestorovom modeli."

        zdroj = self.priestorový_model.objekty.get(zdroj_identifikátor)
        cieľ = self.priestorový_model.objekty.get(cieľ_identifikátor)

        if zdroj is None or cieľ is None:
            return None

        # Simplifikovaná cesta - priamo od zdroja k cieľu
        cesta: List[Tuple[float, float, float]] = [zdroj.pozícia]

        # Pridanie bodov cesty na základe vzťahov
        for vzťah in self.priestorový_model.vzťahy.values():
            if vzťah.zdroj_identifikátor == zdroj_identifikátor and vzťah.cieľ_identifikátor == cieľ_identifikátor:
                cesta.append(cieľ.pozícia)
                break

        return cesta

    def predpovej_pozíciu(
        self, identifikátor_objektu: str, horison: int = 1,
        s_nezistotou: bool = True,
    ) -> Optional[Dict[str, Any]]:
        """Lineárne extrapoluje z posledných dvoch časovaných pozorovaní.

        ``horison`` je počet krokov po 0,1 sekundy. Bez dvoch platných
        pozorovaní alebo pri neplatnom horizonte sa predikcia odmietne.
        Výsledok je odhad, nie zaznamenaná poloha ani záruka budúceho stavu.
        """
        objekt = self.priestorový_model.objekty.get(identifikátor_objektu)
        vzorky = self._pohybove_vzorky.get(identifikátor_objektu, [])
        if objekt is None or len(vzorky) < 2:
            return None
        try:
            kroky = float(horison)
        except (TypeError, ValueError):
            return None
        if not math.isfinite(kroky) or kroky <= 0:
            return None

        (t1, p1), (t2, p2) = vzorky[-2:]
        delta_t = t2 - t1
        if delta_t <= 0:
            return None
        rychlost = tuple((p2[i] - p1[i]) / delta_t for i in range(3))
        delta_predikcie = kroky * 0.1
        predpokladaná_pozícia = tuple(
            p2[i] + rychlost[i] * delta_predikcie for i in range(3)
        )
        if not all(math.isfinite(v) for v in predpokladaná_pozícia):
            return None

        self._poradie_predikcie += 1
        identifikátor_predikcie = f"predikcia_{self._poradie_predikcie}"
        predikcia = {
            "identifikátor_predikcie": identifikátor_predikcie,
            "identifikátor_objektu": identifikátor_objektu,
            "pozícia_posledného_pozorovania": p2,
            "čas_posledného_pozorovania": t2,
            "predpokladaná_pozícia": predpokladaná_pozícia,
            "čas_predikcie": t2 + delta_predikcie,
            "rýchlosť_z_pozorovaní": rychlost,
            "horison": horison,
            "istota": 0.5,
            "neistota_zahrnuta": bool(s_nezistotou),
            "zdroj": "lineárna_extrapolácia_z_dvoch_posledných_pozorovaní",
            "je_pozorovanie": False,
            "stav_overenia": "čaká_na_pozorovanie",
            "alternatívy": [],
        }
        self._história_predikcií.append(dict(predikcia))
        del self._história_predikcií[:-100]
        return predikcia

    def rozpoznaj_konflikt(self, identifikátor_1: str, identifikátor_2: str) -> Optional[Dict[str, Any]]:
        "Rozpoznáva priestorové konflikty (prekrývanie, smerové konflikty)."

        objekt_1 = self.priestorový_model.objekty.get(identifikátor_1)
        objekt_2 = self.priestorový_model.objekty.get(identifikátor_2)

        if objekt_1 is None or objekt_2 is None:
            return None

        # Výpočet vzdialenosť medzi objektmi
        vzdialenosť = self._vypočítaj_vzdialenosť(objekt_1.pozícia, objekt_2.pozícia)

        # Priemerná šírka/objectov pre detekciu prekrývania
        priemerná_šírka = (objekt_1.dimenzie[0] + objekt_2.dimenzie[0]) / 2
        priemerná_výška = (objekt_1.dimenzie[1] + objekt_2.dimenzie[1]) / 2

        konflikt: Dict[str, Any] = {
            "existuje": False,
            "typ": "",
            "popis": "",
        }

        # Ak je vzdialenosť menšia ako priemerná šírka, je to konflikt prekrývania
        if vzdialenosť < priemerná_šírka:
            konflikt["existuje"] = True
            konflikt["typ"] = "prekrývanie"
            konflikt["popis"] = f"Objekty {identifikátor_1} a {identifikátor_2} prekrývajú sa"

        # Kontrola smerových konfliktov
        if (objekt_1.pozícia[0] < objekt_2.pozícia[0] and objekt_1.orientácia[0] > objekt_2.orientácia[0]) or \
           (objekt_1.pozícia[0] > objekt_2.pozícia[0] and objekt_1.orientácia[0] < objekt_2.orientácia[0]):
            if not konflikt["existuje"]:
                konflikt["existuje"] = True
                konflikt["typ"] = "smerový_konflikt"
                konflikt["popis"] = f"Objekty {identifikátor_1} a {identifikátor_2} smerujú jeden k kóli"

        return konflikt

    def získej_prehled(self) -> Dict[str, Any]:
        "Vrátenie prehľadu celého priestorového modelu."

        return {
            "počet_objektov": len(self.priestorový_model.objekty),
            "počet_vzťahov": len(self.priestorový_model.vzťahy),
            "počet_rámcov": len(self.priestorový_model.rámce),
            "objekty": {
                k: {
                    "popis": v.popis,
                    "typ": v.typ,
                    "pozícia": v.pozícia,
                    "orientácia": v.orientácia,
                    "dimenzie": v.dimenzie,
                    "masa": v.masa,
                }
                for k, v in self.priestorový_model.objekty.items()
            },
            "vzťahy": {
                k: {
                    "typ": v.typ_vzťahu,
                    "vzdialenosť": v.vzdialenosť,
                    "istota": v.istota,
                }
                for k, v in self.priestorový_model.vzťahy.items()
            },
            "rámce": {
                k: {
                    "meno": v.meno,
                    "typ": v.typ,
                    "rozsah": v.rozsah,
                }
                for k, v in self.priestorový_model.rámce.items()
            },
        }

    def get_história_operácií(self) -> list[Dict[str, Any]]:
        "Vrátenie histórie operácií."
        return list(self._história_operácií)