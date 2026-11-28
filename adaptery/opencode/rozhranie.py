"""Príprava rozhrania pre budúcu integráciu s OpenCode (dohľad nad reláciami/projektmi)."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from jadro.spolocne.kontrakty import novy_id, teraz_iso


@dataclass
class ProjektovyKontext:
    identifikator_projektu: str
    cesta: str
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class PracovnaRelacia:
    identifikator: str
    projekt: ProjektovyKontext
    stav: str = "pripravena"
    cas_vytvorenia: str = field(default_factory=teraz_iso)


class OpenCodeRozhranie:
    """Budúca riadiaca vrstva – zatiaľ len evidencia a kontrakty, bez aktívnych volaní."""

    def __init__(self) -> None:
        self._relacie: dict[str, PracovnaRelacia] = {}

    def vytvor_relaciu(self, projekt: ProjektovyKontext) -> PracovnaRelacia:
        rel = PracovnaRelacia(identifikator=novy_id("oc"), projekt=projekt)
        self._relacie[rel.identifikator] = rel
        return rel

    def zoznam_relacii(self) -> list[PracovnaRelacia]:
        return list(self._relacie.values())

    def stav_integracie(self) -> dict[str, Any]:
        return {
            "aktivna": False,
            "pripravene": True,
            "dovod": "Integrácia s OpenCode je pripravená ako rozhranie; vyžaduje konfiguráciu/autorizáciu.",
            "pocet_relacii": len(self._relacie),
        }
