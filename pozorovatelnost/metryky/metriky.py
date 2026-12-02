"""Zber metrík."""
from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from typing import Any


@dataclass
class Metrika:
    nazov: str
    hodnota: float
    jednotka: str = ""
    cas: float = field(default_factory=time.time)
    stitky: dict[str, str] = field(default_factory=dict)


class ZberacMetrik:
    def __init__(self) -> None:
        self._metryky: list[Metrika] = []
        self._lock = threading.RLock()

    def zaznamenaj(self, nazov: str, hodnota: float, jednotka: str = "", **stitky: str) -> Metrika:
        m = Metrika(nazov=nazov, hodnota=float(hodnota), jednotka=jednotka, stitky=dict(stitky))
        with self._lock:
            self._metryky.append(m)
        return m

    def casovac(self, nazov: str):
        class _Ctx:
            def __init__(self, zberac: ZberacMetrik, n: str):
                self.z = zberac; self.n = n; self.t0 = 0.0
            def __enter__(self): self.t0 = time.monotonic(); return self
            def __exit__(self, *a): self.z.zaznamenaj(self.n, (time.monotonic()-self.t0)*1000.0, "ms")
        return _Ctx(self, nazov)

    @property
    def metriky(self) -> list[Metrika]:
        with self._lock:
            return list(self._metryky)

    def suhrn(self) -> dict[str, Any]:
        with self._lock:
            return {"pocet": len(self._metryky), "nazvy": sorted({m.nazov for m in self._metryky})}
