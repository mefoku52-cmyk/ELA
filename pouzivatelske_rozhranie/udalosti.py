"""
Správa udalostí a chybových stavov multimodálnej komunikácie.

Pri multimodálnej komunikácii prebieha spracovanie v krokoch:
príjem vstupu → validácia → rozpoznanie/spracovanie → generovanie
odpovede → výstup. Každý krok môže zlyhať samostatne.

Tento modul sleduje stav jednotlivých krokov a poskytuje
zrozumiteľné chybové hlásenia, aby sa relácia nedostala do
neurčitého stavu pri zlyhaní jedného kroku.
"""
from __future__ import annotations

import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any


class TypUdalosti(str, Enum):
    PRIJEM_VSTUPU = "prijem_vstupu"
    VALIDACIA = "validacia"
    ROZPOZNAVANIE = "rozpoznavanie"
    SPRACOVANIE = "spracovanie"
    GENEROVANIE_ODPOVEDE = "generovanie_odpovede"
    VYSTUP = "vystup"
    SYNTÉZA_RECI = "synteza_reci"


class StavUdalosti(str, Enum):
    CAKA = "caka"
    PREBIEHA = "prebieha"
    USPESNA = "uspesna"
    NEUSPESNA = "neuspesna"
    PRESKOCENA = "preskocena"


@dataclass(frozen=True, slots=True)
class KomunikacnaUdalost:
    identifikator: str
    identifikator_relacie: str
    typ: str
    stav: str
    cas: str
    chyba: str | None = None
    detail: dict[str, Any] | None = None

    def ako_slovnik(self) -> dict[str, Any]:
        return {
            "identifikator": self.identifikator,
            "identifikator_relacie": self.identifikator_relacie,
            "typ": self.typ,
            "stav": self.stav,
            "cas": self.cas,
            "chyba": self.chyba,
            "detail": self.detail,
        }


class SledovacUdalosti:
    """
    Sleduje udalosti v rámci jednej používateľskej relácie.

    Zaisťuje, že každý krok multimodálneho spracovania má
    jasný stav a že pri zlyhaní je zaznamenaná konkrétna
    chyba. Zabraňuje tomu, aby sa relácia dostala do
    neurčitého stavu.
    """

    def __init__(self, identifikator_relacie: str) -> None:
        self._identifikator_relacie = identifikator_relacie
        self._udalosti: list[KomunikacnaUdalost] = []
        self._lock = threading.RLock()

    @staticmethod
    def _aktualny_cas() -> str:
        return datetime.now(timezone.utc).isoformat()

    def zaznamenaj_zaciatok(
        self,
        typ: TypUdalosti,
        detail: dict[str, Any] | None = None,
    ) -> KomunikacnaUdalost:
        with self._lock:
            udalost = KomunikacnaUdalost(
                identifikator=f"{typ.value}_{len(self._udalosti)}",
                identifikator_relacie=self._identifikator_relacie,
                typ=typ.value,
                stav=StavUdalosti.PREBIEHA.value,
                cas=self._aktualny_cas(),
                detail=detail,
            )
            self._udalosti.append(udalost)
            return udalost

    def zaznamenaj_uspech(
        self,
        typ: TypUdalosti,
        detail: dict[str, Any] | None = None,
    ) -> KomunikacnaUdalost:
        with self._lock:
            udalost = KomunikacnaUdalost(
                identifikator=f"{typ.value}_{len(self._udalosti)}",
                identifikator_relacie=self._identifikator_relacie,
                typ=typ.value,
                stav=StavUdalosti.USPESNA.value,
                cas=self._aktualny_cas(),
                detail=detail,
            )
            self._udalosti.append(udalost)
            return udalost

    def zaznamenaj_neuspech(
        self,
        typ: TypUdalosti,
        chyba: str,
        detail: dict[str, Any] | None = None,
    ) -> KomunikacnaUdalost:
        with self._lock:
            udalost = KomunikacnaUdalost(
                identifikator=f"{typ.value}_{len(self._udalosti)}",
                identifikator_relacie=self._identifikator_relacie,
                typ=typ.value,
                stav=StavUdalosti.NEUSPESNA.value,
                cas=self._aktualny_cas(),
                chyba=chyba,
                detail=detail,
            )
            self._udalosti.append(udalost)
            return udalost

    def zaznamenaj_preskocenie(
        self,
        typ: TypUdalosti,
        detail: dict[str, Any] | None = None,
    ) -> KomunikacnaUdalost:
        with self._lock:
            udalost = KomunikacnaUdalost(
                identifikator=f"{typ.value}_{len(self._udalosti)}",
                identifikator_relacie=self._identifikator_relacie,
                typ=typ.value,
                stav=StavUdalosti.PRESKOCENA.value,
                cas=self._aktualny_cas(),
                detail=detail,
            )
            self._udalosti.append(udalost)
            return udalost

    @property
    def udalosti(self) -> list[KomunikacnaUdalost]:
        with self._lock:
            return list(self._udalosti)

    def posledna_udalost(self) -> KomunikacnaUdalost | None:
        with self._lock:
            if not self._udalosti:
                return None
            return self._udalosti[-1]

    def udalosti_typu(
        self,
        typ: TypUdalosti,
    ) -> list[KomunikacnaUdalost]:
        with self._lock:
            return [u for u in self._udalosti if u.typ == typ.value]

    def ma_neuspesnu_udalost(self) -> bool:
        with self._lock:
            return any(
                u.stav == StavUdalosti.NEUSPESNA.value
                for u in self._udalosti
            )

    def vymaz(self) -> None:
        with self._lock:
            self._udalosti.clear()