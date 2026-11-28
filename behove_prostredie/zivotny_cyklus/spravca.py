"""Správa životného cyklu systému."""
from __future__ import annotations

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

    def registruj(self, nazov: str) -> StavKomponentu:
        komp = StavKomponentu(nazov=nazov, stav="pripraveny")
        self._komponenty[nazov] = komp
        self.udalosti.zapis("zivotny_cyklus.registracia", "spravca_zivotneho_cyklu", komponent=nazov)
        return komp

    def oznac_chybu(self, nazov: str, detail: str = "") -> None:
        if nazov in self._komponenty:
            self._komponenty[nazov].stav = "chyba"
            self._komponenty[nazov].detail = detail
        self.udalosti.zapis("zivotny_cyklus.chyba", "spravca_zivotneho_cyklu", komponent=nazov, detail=detail)

    def ukonci(self) -> None:
        for k in self._komponenty.values():
            k.stav = "ukonceny"
        self.udalosti.zapis("zivotny_cyklus.ukoncenie", "spravca_zivotneho_cyklu")

    @property
    def komponenty(self) -> dict[str, StavKomponentu]:
        return dict(self._komponenty)

    def zdravotny_stav(self) -> dict[str, Any]:
        return {n: {"stav": k.stav, "detail": k.detail} for n, k in self._komponenty.items()}
