"""Štruktúrované logovanie bez citlivých údajov."""
from __future__ import annotations

import re
import threading
from dataclasses import dataclass, field
from typing import Any

from jadro.spolocne.kontrakty import teraz_iso, novy_id

_CITLIVE = re.compile(r"(heslo|token|kluc|secret|password|api[_-]?key|authorization)", re.I)


def _redakcia(obj: Any) -> Any:
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            if _CITLIVE.search(str(k)):
                out[k] = "***"
            else:
                out[k] = _redakcia(v)
        return out
    if isinstance(obj, list):
        return [_redakcia(x) for x in obj]
    return obj


@dataclass
class LogZaznam:
    id: str
    cas: str
    uroven: str
    sprava: str
    zdroj: str
    korelacny_id: str | None = None
    detail: dict[str, Any] = field(default_factory=dict)


class StrukturovanyLogger:
    def __init__(self) -> None:
        self._zaznamy: list[LogZaznam] = []
        self._lock = threading.RLock()

    def _log(self, uroven: str, sprava: str, zdroj: str = "system", korelacny_id: str | None = None, **detail: Any) -> LogZaznam:
        z = LogZaznam(
            id=novy_id("log"),
            cas=teraz_iso(),
            uroven=uroven,
            sprava=sprava,
            zdroj=zdroj,
            korelacny_id=korelacny_id,
            detail=_redakcia(dict(detail)),
        )
        with self._lock:
            self._zaznamy.append(z)
        return z

    def info(self, sprava: str, zdroj: str = "system", korelacny_id: str | None = None, **detail: Any) -> LogZaznam:
        return self._log("INFO", sprava, zdroj, korelacny_id, **detail)

    def upozornenie(self, sprava: str, zdroj: str = "system", korelacny_id: str | None = None, **detail: Any) -> LogZaznam:
        return self._log("WARN", sprava, zdroj, korelacny_id, **detail)

    def chyba(self, sprava: str, zdroj: str = "system", korelacny_id: str | None = None, **detail: Any) -> LogZaznam:
        return self._log("ERROR", sprava, zdroj, korelacny_id, **detail)

    @property
    def zaznamy(self) -> list[LogZaznam]:
        with self._lock:
            return list(self._zaznamy)

    def export(self) -> list[dict[str, Any]]:
        with self._lock:
            return [z.__dict__ for z in self._zaznamy]
