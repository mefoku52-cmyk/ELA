"""Kontrolovateľný autonómny cyklus ELA.

Cyklus je bezpečný by default: používa existujúci orchestrátor v read-only režime,
nezapisuje mimo úložiska projektu, podporuje stop signál a limit iterácií.
"""
from __future__ import annotations

import json
import threading
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Callable

from jadro.spolocne.kontrakty import novy_id, teraz_iso


@dataclass
class StavAutonomnehoBehu:
    beh_id: str
    bezi: bool = False
    iteracia: int = 0
    posledny_vysledok: dict[str, Any] | None = None
    chyba: str | None = None
    zaciatok: str = field(default_factory=teraz_iso)
    koniec: str | None = None
    identifikator_relacie: str = "autonomna-relacia"
    checkpoint_cesta: str | None = None
    obnovene_z_checkpointu: bool = False
    posledny_checkpoint: str | None = None

    def ako_slovnik(self) -> dict[str, Any]:
        return asdict(self)


class AutonomnyBeh:
    def __init__(self, system: Any, stop_event: threading.Event | None = None, checkpoint_cesta: str | Path | None = None) -> None:
        self.system = system
        self.stop_event = stop_event or threading.Event()
        self._lock = threading.RLock()
        self.checkpoint_cesta = Path(checkpoint_cesta) if checkpoint_cesta is not None else None
        self.stav = StavAutonomnehoBehu(beh_id=novy_id("auto"), checkpoint_cesta=str(self.checkpoint_cesta) if self.checkpoint_cesta else None)

    def _uloz_checkpoint(self) -> None:
        if self.checkpoint_cesta is None:
            return
        self.checkpoint_cesta.parent.mkdir(parents=True, exist_ok=True)
        docasny = self.checkpoint_cesta.with_suffix(self.checkpoint_cesta.suffix + ".tmp")
        data = self.stav.ako_slovnik()
        data["posledny_checkpoint"] = teraz_iso()
        docasny.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        docasny.replace(self.checkpoint_cesta)
        self.stav.posledny_checkpoint = data["posledny_checkpoint"]

    def nacitaj_checkpoint(self) -> StavAutonomnehoBehu | None:
        if self.checkpoint_cesta is None or not self.checkpoint_cesta.exists():
            return None
        try:
            data = json.loads(self.checkpoint_cesta.read_text(encoding="utf-8"))
        except Exception:
            return None
        with self._lock:
            for k, v in data.items():
                if hasattr(self.stav, k):
                    setattr(self.stav, k, v)
            self.stav.obnovene_z_checkpointu = True
            self.stav.bezi = False
            self.stav.checkpoint_cesta = str(self.checkpoint_cesta)
        return self.stav

    def zastav(self) -> None:
        self.stop_event.set()
        with self._lock:
            self.stav.bezi = False
            self.stav.koniec = teraz_iso()
            self._uloz_checkpoint()

    def spust(
        self,
        vstupy: list[str] | None = None,
        generator_vstupu: Callable[[int, dict[str, Any] | None], str | None] | None = None,
        identifikator_relacie: str = "autonomna-relacia",
        max_iteracii: int = 10,
        interval_s: float = 0.0,
        schvalene: bool = False,
        reset_stop_event: bool = False,
        obnov_z_checkpointu: bool = False,
    ) -> StavAutonomnehoBehu:
        if max_iteracii < 1:
            raise ValueError("max_iteracii musi byt aspon 1")
        if obnov_z_checkpointu:
            self.nacitaj_checkpoint()
        with self._lock:
            self.stav.bezi = True
            self.stav.chyba = None
            self.stav.koniec = None
            self.stav.identifikator_relacie = identifikator_relacie
            self.stav.checkpoint_cesta = str(self.checkpoint_cesta) if self.checkpoint_cesta else None
        if reset_stop_event:
            self.stop_event.clear()
        posledny: dict[str, Any] | None = self.stav.posledny_vysledok
        start_iteracia = self.stav.iteracia + 1 if obnov_z_checkpointu and self.stav.iteracia > 0 else 1
        try:
            if self.stop_event.is_set():
                with self._lock:
                    self.stav.bezi = False
                    self.stav.koniec = teraz_iso()
                    self._uloz_checkpoint()
                return self.stav
            for i in range(start_iteracia, max_iteracii + 1):
                if self.stop_event.is_set():
                    break
                obsah: str | None
                if generator_vstupu is not None:
                    obsah = generator_vstupu(i, posledny)
                elif vstupy:
                    obsah = vstupy[(i - 1) % len(vstupy)]
                else:
                    obsah = None
                if obsah is None:
                    break
                vys = self.system.spracuj_pozadavku(
                    obsah,
                    identifikator_relacie=identifikator_relacie,
                    typ_vstupu="text",
                    schvalene=schvalene,
                )
                posledny = vys.ako_slovnik() if hasattr(vys, "ako_slovnik") else dict(vys)
                with self._lock:
                    self.stav.iteracia = i
                    self.stav.posledny_vysledok = posledny
                    self._uloz_checkpoint()
                # Spätná väzba z vlastného vyhodnotenia - kontrolovateľná, bez zmeny bezpečnosti
                if hasattr(self.system, "pridaj_spatnu_vazbu"):
                    hodnotenie = "pozitivne" if posledny.get("uspesna") else "negativne"
                    ciel_id = (posledny.get("metadata") or {}).get("poznatok_id")
                    self.system.pridaj_spatnu_vazbu(
                        hodnotenie=hodnotenie,
                        komentar="autonomne_vyhodnotenie",
                        ciel_id=ciel_id,
                        kontext=obsah,
                        dovod="autonomny_cyklus",
                        metadata={"beh_id": self.stav.beh_id, "iteracia": i},
                    )
                if interval_s > 0:
                    # spánok po častiach, aby bol stop responsívny
                    koniec = time.monotonic() + interval_s
                    while time.monotonic() < koniec:
                        if self.stop_event.is_set():
                            break
                        time.sleep(min(0.05, interval_s))
            with self._lock:
                self.stav.bezi = False
                self.stav.koniec = teraz_iso()
                self._uloz_checkpoint()
            return self.stav
        except Exception as e:
            with self._lock:
                self.stav.bezi = False
                self.stav.chyba = str(e)
                self.stav.koniec = teraz_iso()
                self._uloz_checkpoint()
            return self.stav
