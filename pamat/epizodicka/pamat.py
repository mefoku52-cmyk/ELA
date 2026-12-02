"""Epizodická pamäť – špecializovaný pohľad nad dlhodobou pamäťou."""
from __future__ import annotations

from typing import Any

from pamat.rozhranie.modely import TypPamate, ZaznamPamate
from pamat.sprava.spravca import SpravcaPamate


class EpizodickaPamat:
    def __init__(self, spravca: SpravcaPamate) -> None:
        self.spravca = spravca

    def uloz(self, obsah: str, metadata: dict[str, Any] | None = None, povod: str = "epizodicka", korelacny_id: str | None = None) -> ZaznamPamate | None:
        meta = dict(metadata or {})
        meta.setdefault("casovy_kontext", "epizoda")
        return self.spravca.uloz_dlhodobo(TypPamate.EPIZODICKA.value, obsah, meta, povod, 0.8, korelacny_id)

    def vyhladaj(self, dotaz: str, limit: int = 10):
        return self.spravca.dlhodoba.vyhladaj(dotaz, limit=limit, typ=TypPamate.EPIZODICKA.value)
