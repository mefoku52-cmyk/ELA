"""Globálny priestor: zdieľaná oblasť pre obsah, ktorý uspel v súťaži o pozornosť."""
from __future__ import annotations

from typing import Callable

from jadro.pozornost.pozornost import PolozkaPozornosti, VysledokPozornosti
from jadro.spolocne.udalosti import SberacUdalosti

Odberatel = Callable[[tuple[PolozkaPozornosti, ...]], None]


class GlobalnyPriestor:
    def __init__(self, kapacita: int = 5, udalosti: SberacUdalosti | None = None) -> None:
        if int(kapacita) < 1:
            raise ValueError("kapacita musi byt aspon 1")
        self.kapacita = int(kapacita)
        self.udalosti = udalosti or SberacUdalosti()
        self._obsah: list[PolozkaPozornosti] = []
        self._odberatelia: list[Odberatel] = []
        self._chyby: list[str] = []

    def odoberaj(self, callback: Odberatel) -> None:
        self._odberatelia.append(callback)

    def zverejni(self, vysledok: VysledokPozornosti, korelacny_identifikator: str | None = None) -> int:
        self._obsah.extend(vysledok.vybrane)
        if len(self._obsah) > self.kapacita:
            self._obsah = self._obsah[-self.kapacita:]
        for cb in list(self._odberatelia):
            try:
                cb(vysledok.vybrane)
            except Exception as exc:
                # Chyba odberateľa sa eviduje, nestráca sa ticho.
                self._chyby.append(f"{type(exc).__name__}: {exc}")
                self.udalosti.zapis(
                    "globalny_priestor.chyba_odberatela", "globalny_priestor",
                    korelacny_identifikator, chyba=str(exc),
                )
        self.udalosti.zapis(
            "globalny_priestor.zverejnenie", "globalny_priestor",
            korelacny_identifikator, pocet=len(vysledok.vybrane),
        )
        return len(vysledok.vybrane)

    @property
    def obsah(self) -> list[PolozkaPozornosti]:
        return list(self._obsah)

    @property
    def chyby_odberatelov(self) -> list[str]:
        return list(self._chyby)

    def vymaz(self) -> None:
        self._obsah.clear()
