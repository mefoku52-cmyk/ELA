"""Sémantická pamäť."""
from __future__ import annotations

from typing import Any

from pamat.rozhranie.modely import TypPamate, ZaznamPamate
from pamat.sprava.spravca import SpravcaPamate


class SemantickaPamat:
    def __init__(self, spravca: SpravcaPamate) -> None:
        self.spravca = spravca

    def uloz(self, obsah: str, metadata: dict[str, Any] | None = None, povod: str = "semanticka", doveryhodnost: float = 0.7, korelacny_id: str | None = None) -> ZaznamPamate | None:
        return self.spravca.uloz_dlhodobo(TypPamate.SEMANTICKA.value, obsah, dict(metadata or {}), povod, doveryhodnost, korelacny_id)

    def vyhladaj(self, dotaz: str, limit: int = 10):
        return self.spravca.dlhodoba.vyhladaj(dotaz, limit=limit, typ=TypPamate.SEMANTICKA.value)
