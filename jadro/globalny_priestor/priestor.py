"""Globálny priestor: zdieľaná oblasť pre obsah, ktorý uspel v súťaži o pozornosť."""
from __future__ import annotations

import threading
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
        self._lock = threading.RLock()

    def odoberaj(self, callback: Odberatel) -> None:
        with self._lock:
            self._odberatelia.append(callback)

    def zverejni(self, vysledok: VysledokPozornosti, korelacny_identifikator: str | None = None) -> int:
        with self._lock:
            self._obsah.extend(vysledok.vybrane)
            if len(self._obsah) > self.kapacita:
                self._obsah = self._obsah[-self.kapacita:]
            odberatelia = list(self._odberatelia)
            vybrane = tuple(vysledok.vybrane)
        for cb in odberatelia:
            try:
                cb(vybrane)
            except Exception as exc:
                with self._lock:
                    self._chyby.append(f"{type(exc).__name__}: {exc}")
                self.udalosti.zapis(
                    "globalny_priestor.chyba_odberatela", "globalny_priestor",
                    korelacny_identifikator, chyba=str(exc),
                )
        self.udalosti.zapis(
            "globalny_priestor.zverejnenie", "globalny_priestor",
            korelacny_identifikator, pocet=len(vybrane),
        )
        return len(vybrane)

    @property
    def obsah(self) -> list[PolozkaPozornosti]:
        with self._lock:
            return list(self._obsah)

    @property
    def chyby_odberatelov(self) -> list[str]:
        with self._lock:
            return list(self._chyby)

    def vymaz(self) -> None:
        with self._lock:
            self._obsah.clear()
