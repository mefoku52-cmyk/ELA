"""Provider-agnostické rozhranie pre externé modely (predvolene vypnuté)."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass
class PoziadavkaNaModel:
    prompt: str
    kontext: dict[str, Any] = field(default_factory=dict)
    timeout_s: float = 30.0
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class OdpovedModelu:
    uspesna: bool
    obsah: str = ""
    kod_chyby: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


class PoskytovatelModelu(ABC):
    nazov: str = "zakladny"

    @abstractmethod
    def je_povoleny(self) -> bool:
        ...

    @abstractmethod
    def odosli(self, poziadavka: PoziadavkaNaModel) -> OdpovedModelu:
        ...
