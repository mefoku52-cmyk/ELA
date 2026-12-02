"""Executor akcií – vykonáva iba po bezpečnostnej kontrole."""
from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable

from jadro.spolocne.kontrakty import NavrhAkcie, novy_id, teraz_iso
from jadro.spolocne.udalosti import SberacUdalosti
from bezpecnost.runtime.kontrola import BezpecnostnyRuntime


class StavAkcie(str, Enum):
    USPESNA = "uspesna"
    CHYBA = "chyba"
    ZAMIETNUTA = "zamietnuta"
    ZRUSENA = "zrusena"
    TIMEOUT = "timeout"


@dataclass
class VysledokAkcie:
    identifikator: str
    navrh_id: str
    stav: str
    sprava: str
    vystup: Any = None
    cas: str = field(default_factory=teraz_iso)
    audit_id: str | None = None


class Executor:
    def __init__(self, bezpecnost: BezpecnostnyRuntime, udalosti: SberacUdalosti | None = None) -> None:
        self.bezpecnost = bezpecnost
        self.udalosti = udalosti or SberacUdalosti()
        self._historia: list[VysledokAkcie] = []
        self._zrusene: set[str] = set()
        self._lock = threading.RLock()

    def zrus(self, navrh_id: str) -> None:
        with self._lock:
            self._zrusene.add(navrh_id)

    def vykonaj(self, navrh: NavrhAkcie, schvalene: bool = False, handler: Callable[[NavrhAkcie], Any] | None = None, timeout_s: float | None = None) -> VysledokAkcie:
        with self._lock:
            zrusene = navrh.identifikator in self._zrusene
        if zrusene:
            vys = VysledokAkcie(novy_id("exec"), navrh.identifikator, StavAkcie.ZRUSENA.value, "Akcia bola zrušená pred vykonaním.")
            with self._lock:
                self._historia.append(vys)
            return vys

        kontrola = self.bezpecnost.skontroluj_akciu(navrh.typ_akcie, navrh.parametre, schvalene=schvalene)
        if not kontrola.povolene:
            stav = StavAkcie.ZAMIETNUTA.value
            vys = VysledokAkcie(novy_id("exec"), navrh.identifikator, stav, kontrola.dovod, None, audit_id=kontrola.audit_id)
            self.udalosti.zapis("executor.zamietnute", "executor", navrh_id=navrh.identifikator, dovod=kontrola.dovod)
            with self._lock:
                self._historia.append(vys)
            return vys

        # Bezpečné vykonanie: predvolene simulácia/dry-run
        start = time.monotonic()
        try:
            if handler is not None:
                vystup = handler(navrh)
            else:
                vystup = self._predvoleny_handler(navrh)
            if timeout_s is not None and (time.monotonic() - start) > timeout_s:
                raise TimeoutError("Prekročený časový limit vykonania.")
            vys = VysledokAkcie(novy_id("exec"), navrh.identifikator, StavAkcie.USPESNA.value, "Akcia vykonaná (bezpečný režim).", vystup, audit_id=kontrola.audit_id)
            self.udalosti.zapis("executor.uspech", "executor", navrh_id=navrh.identifikator)
        except TimeoutError as e:
            vys = VysledokAkcie(novy_id("exec"), navrh.identifikator, StavAkcie.TIMEOUT.value, str(e), audit_id=kontrola.audit_id)
            self.udalosti.zapis("executor.timeout", "executor", navrh_id=navrh.identifikator)
        except Exception as e:
            vys = VysledokAkcie(novy_id("exec"), navrh.identifikator, StavAkcie.CHYBA.value, f"Chyba vykonania: {e}", audit_id=kontrola.audit_id)
            self.udalosti.zapis("executor.chyba", "executor", navrh_id=navrh.identifikator, chyba=str(e))
        with self._lock:
            self._historia.append(vys)
        return vys

    def _predvoleny_handler(self, navrh: NavrhAkcie) -> Any:
        # Dry-run/simulácia – žiadne reálne externé/hardvérové účinky
        if navrh.typ_akcie == "citanie":
            return {"režim": "dry-run", "akcia": "citanie", "stav": "ok", "parametre": dict(navrh.parametre)}
        if navrh.typ_akcie == "zapis":
            return {"režim": "dry-run", "akcia": "zapis", "stav": "simulovane", "parametre": dict(navrh.parametre)}
        return {"režim": "dry-run", "akcia": navrh.typ_akcie, "stav": "simulovane"}

    @property
    def historia(self) -> list[VysledokAkcie]:
        with self._lock:
            return list(self._historia)
