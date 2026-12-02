"""Núdzové zastavenie."""
from __future__ import annotations

import threading
from dataclasses import dataclass, field
from jadro.spolocne.kontrakty import teraz_iso


@dataclass
class StavNudzovehoZastavenia:
    _aktivne: bool = False
    dovod: str = ""
    cas_aktivacie: str | None = None
    _lock: threading.RLock = field(default_factory=threading.RLock, repr=False, compare=False)

    @property
    def je_aktivne(self) -> bool:
        with self._lock:
            return self._aktivne

    def aktivuj(self, dovod: str = "") -> None:
        with self._lock:
            self._aktivne = True
            self.dovod = dovod
            self.cas_aktivacie = teraz_iso()

    def deaktivuj(self) -> None:
        with self._lock:
            self._aktivne = False
            self.dovod = ""
            self.cas_aktivacie = None
