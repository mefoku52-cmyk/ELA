from __future__ import annotations

from dataclasses import asdict, dataclass
from enum import Enum
from typing import Any
import json


VERZIA_PROTOKOLU = "1.0"


class TypVstupu(str, Enum):
    TEXT = "text"
    AUDIO = "audio"
    IMAGE = "image"


class StavRozhrania(str, Enum):
    PRIPRAVENE = "pripravene"
    CAKA_NA_ODPOVED = "caka_na_odpoved"
    DOKONCENE = "dokoncene"
    CHYBA = "chyba"
    UKONCENE = "ukoncene"


@dataclass(frozen=True, slots=True)
class MediaMetadata:
    """
    Metadáta mediálnej prílohy správy.

    Samotné binárne dáta sa neprenášajú v správe. Uchovávajú sa
    samostatne a správa obsahuje iba referenciu na ne.
    """
    identifikator_media: str
    mime_typ: str
    velkost: int
    referencia: str

    def ako_slovnik(self) -> dict[str, Any]:
        return asdict(self)

    def ako_json(self) -> str:
        return json.dumps(
            self.ako_slovnik(),
            ensure_ascii=False,
            separators=(",", ":"),
        )


@dataclass(frozen=True, slots=True)
class ZiadostPouzivatela:
    identifikator: str
    identifikator_relacie: str
    cas_vytvorenia: str
    typ_vstupu: str
    obsah: str
    verzia_protokolu: str = VERZIA_PROTOKOLU
    media: MediaMetadata | None = None

    def ako_slovnik(self) -> dict[str, Any]:
        return asdict(self)

    def ako_json(self) -> str:
        return json.dumps(
            self.ako_slovnik(),
            ensure_ascii=False,
            separators=(",", ":"),
        )


@dataclass(frozen=True, slots=True)
class OdpovedEla:
    identifikator_ziadosti: str
    cas_vytvorenia: str
    obsah: str
    uspesna: bool
    kod_chyby: str | None = None
    verzia_protokolu: str = VERZIA_PROTOKOLU
    media: MediaMetadata | None = None

    def ako_slovnik(self) -> dict[str, Any]:
        return asdict(self)

    def ako_json(self) -> str:
        return json.dumps(
            self.ako_slovnik(),
            ensure_ascii=False,
            separators=(",", ":"),
        )
