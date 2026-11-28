"""Modely pamäte."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from jadro.spolocne.kontrakty import novy_id, teraz_iso


class TypPamate(str, Enum):
    PRACOVNA = "pracovna"
    EPIZODICKA = "epizodicka"
    SEMANTICKA = "semanticka"
    PROCEDURALNA = "proceduralna"


@dataclass
class ZaznamPamate:
    identifikator: str
    typ: str
    obsah: str
    metadata: dict[str, Any] = field(default_factory=dict)
    povod: str = "neznamy"
    doveryhodnost: float = 0.5
    cas_vytvorenia: str = field(default_factory=teraz_iso)
    cas_aktualizacie: str = field(default_factory=teraz_iso)
    korelacny_identifikator: str | None = None
    aktivny: bool = True

    def ako_slovnik(self) -> dict[str, Any]:
        return {
            "identifikator": self.identifikator,
            "typ": self.typ,
            "obsah": self.obsah,
            "metadata": dict(self.metadata),
            "povod": self.povod,
            "doveryhodnost": self.doveryhodnost,
            "cas_vytvorenia": self.cas_vytvorenia,
            "cas_aktualizacie": self.cas_aktualizacie,
            "korelacny_identifikator": self.korelacny_identifikator,
            "aktivny": self.aktivny,
        }


@dataclass
class VysledokVyhladavania:
    zaznamy: list[ZaznamPamate]
    pocet: int
