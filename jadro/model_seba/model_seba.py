"""Model seba: evidencia, ktoré schopnosti systému sú podložené výsledkami."""
from __future__ import annotations

from dataclasses import dataclass

from jadro.spolocne.udalosti import SberacUdalosti


@dataclass(frozen=True)
class StavSchopnosti:
    nazov: str
    uspechy: int
    zlyhania: int
    stav: str  # neoverene, overene, nestabilne, chyba


class ModelSeba:
    """Schopnosť je 'overene' len po aspoň jednom úspechu a bez zlyhania."""

    def __init__(self, udalosti: SberacUdalosti | None = None) -> None:
        self.udalosti = udalosti or SberacUdalosti()
        self._uspechy: dict[str, int] = {}
        self._zlyhania: dict[str, int] = {}

    def zaznamenaj_vysledok(self, schopnost: str, uspesny: bool) -> StavSchopnosti:
        cielovy = self._uspechy if uspesny else self._zlyhania
        cielovy[schopnost] = cielovy.get(schopnost, 0) + 1
        stav = self.stav(schopnost)
        self.udalosti.zapis(
            "model_seba.vysledok", "model_seba",
            schopnost=schopnost, uspesny=bool(uspesny), stav=stav.stav,
        )
        return stav

    def stav(self, schopnost: str) -> StavSchopnosti:
        u = self._uspechy.get(schopnost, 0)
        z = self._zlyhania.get(schopnost, 0)
        if u == 0 and z == 0:
            s = "neoverene"
        elif z == 0:
            s = "overene"
        elif u > 0:
            s = "nestabilne"
        else:
            s = "chyba"
        return StavSchopnosti(schopnost, u, z, s)

    def je_overena(self, schopnost: str) -> bool:
        return self.stav(schopnost).stav == "overene"

    def prehlad(self) -> dict[str, StavSchopnosti]:
        nazvy = sorted(set(self._uspechy) | set(self._zlyhania))
        return {n: self.stav(n) for n in nazvy}
