"""Zber spätnej väzby."""
from __future__ import annotations

import threading
from dataclasses import dataclass, field
from typing import Any

from jadro.spolocne.kontrakty import novy_id, teraz_iso


@dataclass
class SpatnaVazba:
    identifikator: str
    korelacny_id: str | None
    hodnotenie: str  # pozitivne/negativne/neutralne
    komentar: str = ""
    cas: str = field(default_factory=teraz_iso)
    metadata: dict[str, Any] = field(default_factory=dict)
    ciel_id: str | None = None
    dovod: str = ""

    def ako_slovnik(self) -> dict[str, Any]:
        return {
            "identifikator": self.identifikator,
            "korelacny_id": self.korelacny_id,
            "hodnotenie": self.hodnotenie,
            "komentar": self.komentar,
            "cas": self.cas,
            "metadata": dict(self.metadata),
            "ciel_id": self.ciel_id,
            "dovod": self.dovod,
        }


class ZberSpatnejVazby:
    def __init__(self) -> None:
        self._zaznamy: list[SpatnaVazba] = []
        self._lock = threading.RLock()

    def pridaj(
        self,
        hodnotenie: str,
        komentar: str = "",
        korelacny_id: str | None = None,
        ciel_id: str | None = None,
        dovod: str = "",
        **metadata: Any,
    ) -> SpatnaVazba:
        z = SpatnaVazba(
            novy_id("fb"),
            korelacny_id,
            hodnotenie,
            komentar,
            metadata=dict(metadata),
            ciel_id=ciel_id,
            dovod=dovod or komentar,
        )
        with self._lock:
            self._zaznamy.append(z)
        return z

    @property
    def zaznamy(self) -> list[SpatnaVazba]:
        with self._lock:
            return list(self._zaznamy)
