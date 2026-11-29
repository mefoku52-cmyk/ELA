"""Opakované spracovanie: iteratívne spresňovanie, kým neistota neklesne alebo nastane zastavenie."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from jadro.spolocne.udalosti import SberacUdalosti

KrokFunkcia = Callable[[Any, int], tuple[Any, float]]


@dataclass(frozen=True)
class VysledokOpakovania:
    stav: Any
    neistota: float
    iteracie: int
    dovod_zastavenia: str
    historia_neistoty: tuple[float, ...]


class OpakovaneSpracovanie:
    def __init__(
        self,
        max_iteracii: int = 3,
        cielova_neistota: float = 0.2,
        min_zlepsenie: float = 0.01,
        udalosti: SberacUdalosti | None = None,
    ) -> None:
        if int(max_iteracii) < 1:
            raise ValueError("max_iteracii musi byt aspon 1")
        self.max_iteracii = int(max_iteracii)
        self.cielova_neistota = float(cielova_neistota)
        self.min_zlepsenie = float(min_zlepsenie)
        self.udalosti = udalosti or SberacUdalosti()

    def spusti(
        self,
        pociatocny_stav: Any,
        pociatocna_neistota: float,
        krok: KrokFunkcia,
        cielova_neistota: float | None = None,
        max_iteracii: int | None = None,
    ) -> VysledokOpakovania:
        stav = pociatocny_stav
        neistota = float(pociatocna_neistota)
        ciel = self.cielova_neistota if cielova_neistota is None else float(cielova_neistota)
        limit = self.max_iteracii if max_iteracii is None else max(1, int(max_iteracii))
        historia = [neistota]
        if neistota <= ciel:
            return self._koniec(stav, neistota, 0, "cielova_neistota", historia)
        for i in range(1, limit + 1):
            novy_stav, nova = krok(stav, i)
            nova = float(nova)
            if not 0.0 <= nova <= 1.0:
                raise ValueError("krok vratil neistotu mimo intervalu 0..1")
            historia.append(nova)
            if neistota - nova < self.min_zlepsenie:
                # Zhoršený alebo nezlepšený stav sa neprijíma.
                return self._koniec(stav, neistota, i, "bez_zlepsenia", historia)
            stav, neistota = novy_stav, nova
            if neistota <= ciel:
                return self._koniec(stav, neistota, i, "cielova_neistota", historia)
        return self._koniec(stav, neistota, limit, "max_iteracii", historia)

    def _koniec(self, stav: Any, neistota: float, iteracie: int, dovod: str, historia: list[float]) -> VysledokOpakovania:
        self.udalosti.zapis(
            "opakovane_spracovanie.koniec", "opakovane_spracovanie",
            iteracie=iteracie, dovod=dovod, neistota=neistota,
        )
        return VysledokOpakovania(stav, neistota, iteracie, dovod, tuple(historia))
