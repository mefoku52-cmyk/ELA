"""Spoločné dátové kontrakty ELA-AV0.1."""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from enum import Enum
from typing import Any


def teraz_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def novy_id(prefix: str = "id") -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


class TypModalu(str, Enum):
    TEXT = "text"
    AUDIO = "audio"
    IMAGE = "image"
    SYSTEM = "system"


class StavPoziadavky(str, Enum):
    PRIJATA = "prijata"
    SPRACOVAVA_SA = "spracovava_sa"
    CAKA_NA_SCHVALENIE = "caka_na_schvalenie"
    DOKONCENA = "dokoncena"
    ZAMIETNUTA = "zamietnuta"
    CHYBA = "chyba"
    ZRUSENA = "zrusena"


@dataclass(frozen=True, slots=True)
class KontextPoziadavky:
    identifikator_pozadavky: str
    identifikator_relacie: str
    korelacny_identifikator: str
    cas_vytvorenia: str = field(default_factory=teraz_iso)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class InternaReprezentacia:
    identifikator: str
    typ_modalu: str
    obsah: str
    normalizovany_obsah: str
    metadata: dict[str, Any] = field(default_factory=dict)
    neistota: float = 0.0
    cas_vytvorenia: str = field(default_factory=teraz_iso)


@dataclass(frozen=True, slots=True)
class KandidatInterpretacie:
    identifikator: str
    obsah: str
    skore: float
    dovod: str = ""
    neistota: float = 0.0


@dataclass(frozen=True, slots=True)
class NavrhAkcie:
    identifikator: str
    typ_akcie: str
    parametre: dict[str, Any] = field(default_factory=dict)
    dovod: str = ""
    vyzaduje_schvalenie: bool = True
    riziko: str = "nizke"


@dataclass(frozen=True, slots=True)
class VysledokKroku:
    nazov_kroku: str
    uspesny: bool
    vystup: Any = None
    chyba: str | None = None
    cas_vytvorenia: str = field(default_factory=teraz_iso)


@dataclass(frozen=True, slots=True)
class VysledokSystemu:
    identifikator_pozadavky: str
    stav: str
    odpoved: str
    uspesna: bool
    kroky: list[VysledokKroku] = field(default_factory=list)
    navrh_akcie: NavrhAkcie | None = None
    vykonana_akcia: bool = False
    kod_chyby: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def ako_slovnik(self) -> dict[str, Any]:
        def conv(v: Any) -> Any:
            if hasattr(v, "ako_slovnik"):
                return v.ako_slovnik()
            if isinstance(v, list):
                return [conv(x) for x in v]
            if isinstance(v, dict):
                return {k: conv(val) for k, val in v.items()}
            return v
        return conv(asdict(self))
