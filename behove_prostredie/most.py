"""Most medzi P0 rozhraním a plným systémom ELA."""
from __future__ import annotations

from typing import Any

from behove_prostredie.orchestrator import SystemELA
from pouzivatelske_rozhranie.model_sprav import VERZIA_PROTOKOLU


class MostSystemu:
    def __init__(self, system: SystemELA) -> None:
        self.system = system

    def ako_prenos(self, schvalene: bool = False):
        def prenos(data: dict[str, Any]) -> dict[str, Any]:
            obsah = str(data.get("obsah", ""))
            relacia = str(data.get("identifikator_relacie", "lokalna"))
            typ = str(data.get("typ_vstupu", "text"))
            vys = self.system.spracuj_pozadavku(obsah, relacia, typ, metadata=data.get("metadata") or {}, schvalene=schvalene)
            return {
                "identifikator_ziadosti": data.get("identifikator"),
                "verzia_protokolu": VERZIA_PROTOKOLU,
                "obsah": vys.odpoved,
                "uspesna": vys.uspesna,
                "kod_chyby": vys.kod_chyby,
                "media": None,
            }
        return prenos
