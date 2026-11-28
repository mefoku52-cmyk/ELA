"""Jednotné spracovanie chýb pre ELA-AV0.1."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


class ChybaELA(Exception):
    """Základná chyba systému."""

    def __init__(self, sprava: str, kod: str = "CHYBA_ELA", detail: Any = None):
        super().__init__(sprava)
        self.sprava = sprava
        self.kod = kod
        self.detail = detail


class ChybaValidacie(ChybaELA):
    def __init__(self, sprava: str, detail: Any = None):
        super().__init__(sprava, "CHYBA_VALIDACIE", detail)


class ChybaBezpecnosti(ChybaELA):
    def __init__(self, sprava: str, detail: Any = None):
        super().__init__(sprava, "CHYBA_BEZPECNOSTI", detail)


class ChybaAutorizacie(ChybaELA):
    def __init__(self, sprava: str, detail: Any = None):
        super().__init__(sprava, "CHYBA_AUTORIZACIE", detail)


class ChybaPamate(ChybaELA):
    def __init__(self, sprava: str, detail: Any = None):
        super().__init__(sprava, "CHYBA_PAMATE", detail)


class ChybaVykonania(ChybaELA):
    def __init__(self, sprava: str, detail: Any = None):
        super().__init__(sprava, "CHYBA_VYKONANIA", detail)


class ChybaTimeoutu(ChybaELA):
    def __init__(self, sprava: str, detail: Any = None):
        super().__init__(sprava, "CHYBA_TIMEOUTU", detail)


class ChybaNudzovehoZastavenia(ChybaELA):
    def __init__(self, sprava: str = "Núdzové zastavenie je aktívne.", detail: Any = None):
        super().__init__(sprava, "NUDZOVE_ZASTAVENIE", detail)


@dataclass(frozen=True)
class VysledokOperacie:
    uspesna: bool
    sprava: str = ""
    data: Any = None
    kod_chyby: str | None = None

    @staticmethod
    def ok(data: Any = None, sprava: str = "OK") -> "VysledokOperacie":
        return VysledokOperacie(True, sprava, data, None)

    @staticmethod
    def chyba(sprava: str, kod_chyby: str = "CHYBA", data: Any = None) -> "VysledokOperacie":
        return VysledokOperacie(False, sprava, data, kod_chyby)
