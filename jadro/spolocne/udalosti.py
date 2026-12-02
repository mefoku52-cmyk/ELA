"""Jednotný systém udalostí."""
from __future__ import annotations

import threading
from dataclasses import dataclass, field
from typing import Any, Callable

from .kontrakty import novy_id, teraz_iso


@dataclass(frozen=True, slots=True)
class SystemovaUdalost:
    identifikator: str
    typ: str
    zdroj: str
    korelacny_identifikator: str | None = None
    cas: str = field(default_factory=teraz_iso)
    detail: dict[str, Any] = field(default_factory=dict)


class SberacUdalosti:
    def __init__(self) -> None:
        self._udalosti: list[SystemovaUdalost] = []
        self._odberatelia: list[Callable[[SystemovaUdalost], None]] = []
        self._chyby_odberatelov: list[str] = []
        self._lock = threading.RLock()

    def odoberaj(self, callback: Callable[[SystemovaUdalost], None]) -> None:
        with self._lock:
            self._odberatelia.append(callback)

    def zapis(self, typ: str, zdroj: str, korelacny_identifikator: str | None = None, **detail: Any) -> SystemovaUdalost:
        udalost = SystemovaUdalost(
            identifikator=novy_id("evt"),
            typ=typ,
            zdroj=zdroj,
            korelacny_identifikator=korelacny_identifikator,
            detail=dict(detail),
        )
        with self._lock:
            self._udalosti.append(udalost)
            odberatelia = list(self._odberatelia)
        for cb in odberatelia:
            try:
                cb(udalost)
            except Exception as exc:
                with self._lock:
                    self._chyby_odberatelov.append(f"{type(exc).__name__}: {exc}")
        return udalost

    @property
    def udalosti(self) -> list[SystemovaUdalost]:
        with self._lock:
            return list(self._udalosti)

    @property
    def chyby_odberatelov(self) -> list[str]:
        with self._lock:
            return list(self._chyby_odberatelov)

    def vymaz(self) -> None:
        with self._lock:
            self._udalosti.clear()
