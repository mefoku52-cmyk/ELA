"""Správa životného cyklu systému."""
from __future__ import annotations

import threading
from dataclasses import dataclass, field
from typing import Any

from jadro.spolocne.kontrakty import novy_id, teraz_iso
from jadro.spolocne.udalosti import SberacUdalosti


@dataclass
class StavKomponentu:
    nazov: str
    stav: str = "nezainicializovany"  # nezainicializovany, pripraveny, chyba, ukonceny
    detail: str = ""


class SpravcaZivotnehoCyklu:
    def __init__(self, udalosti: SberacUdalosti | None = None) -> None:
        self.udalosti = udalosti or SberacUdalosti()
        self._komponenty: dict[str, StavKomponentu] = {}
        self._lock = threading.RLock()

    def registruj(self, nazov: str) -> StavKomponentu:
        with self._lock:
            komp = StavKomponentu(nazov=nazov, stav="pripraveny")
            self._komponenty[nazov] = komp
        self.udalosti.zapis("zivotny_cyklus.registracia", "spravca_zivotneho_cyklu", komponent=nazov)
        return komp

    def aktualizuj(self, nazov: str, stav: str, detail: str = "") -> StavKomponentu:
        with self._lock:
            if nazov not in self._komponenty:
                komp = StavKomponentu(nazov=nazov, stav="pripraveny")
                self._komponenty[nazov] = komp
            komp = self._komponenty[nazov]
            komp.stav = stav
            komp.detail = detail[:500]
            snapshot = StavKomponentu(nazov=komp.nazov, stav=komp.stav, detail=komp.detail)
        self.udalosti.zapis("zivotny_cyklus.stav", "spravca_zivotneho_cyklu", komponent=nazov, stav=snapshot.stav, detail=snapshot.detail)
        return snapshot

    def oznac_chybu(self, nazov: str, detail: str = "") -> None:
        self.aktualizuj(nazov, "chyba", detail)

    def ukonci(self) -> None:
        with self._lock:
            for k in self._komponenty.values():
                k.stav = "ukonceny"
        self.udalosti.zapis("zivotny_cyklus.ukoncenie", "spravca_zivotneho_cyklu")

    @property
    def komponenty(self) -> dict[str, StavKomponentu]:
        with self._lock:
            return {n: StavKomponentu(k.nazov, k.stav, k.detail) for n, k in self._komponenty.items()}

    def zdravotny_stav(self) -> dict[str, Any]:
        with self._lock:
            return {n: {"stav": k.stav, "detail": k.detail} for n, k in self._komponenty.items()}
