"""Rozhrania pamäťových vrstiev."""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from .modely import ZaznamPamate, VysledokVyhladavania


class RozhraniePamate(ABC):
    @abstractmethod
    def uloz(self, zaznam: ZaznamPamate) -> ZaznamPamate: ...

    @abstractmethod
    def nacitaj(self, identifikator: str) -> ZaznamPamate | None: ...

    @abstractmethod
    def vyhladaj(self, dotaz: str, limit: int = 10, **filtre: Any) -> VysledokVyhladavania: ...


class RozhraniePracovnejPamate(RozhraniePamate):
    @abstractmethod
    def nastav_kontext(self, kluc: str, hodnota: Any, relacia_id: str | None = None) -> None: ...

    @abstractmethod
    def ziskaj_kontext(self, kluc: str, predvolene: Any = None, relacia_id: str | None = None) -> Any: ...

    @abstractmethod
    def vymaz_kontext(self, relacia_id: str | None = None) -> None: ...


class RozhranieDlhdobejPamate(RozhraniePamate):
    @abstractmethod
    def deaktivuj(self, identifikator: str, dovod: str = "") -> bool: ...

    @abstractmethod
    def aktualizuj(self, identifikator: str, **zmeny: Any) -> ZaznamPamate | None: ...
