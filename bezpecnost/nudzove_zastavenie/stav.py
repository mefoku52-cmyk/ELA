"""Núdzové zastavenie."""
from __future__ import annotations

from dataclasses import dataclass, field
from jadro.spolocne.kontrakty import teraz_iso


@dataclass
class StavNudzovehoZastavenia:
    _aktivne: bool = False
    dovod: str = ""
    cas_aktivacie: str | None = None

    @property
    def je_aktivne(self) -> bool:
        return self._aktivne

    def aktivuj(self, dovod: str = "") -> None:
        self._aktivne = True
        self.dovod = dovod
        self.cas_aktivacie = teraz_iso()

    def deaktivuj(self) -> None:
        self._aktivne = False
        self.dovod = ""
        self.cas_aktivacie = None
