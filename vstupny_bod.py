"""Jednotný vstupný bod aplikácie ELA-AV0.1."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from behove_prostredie.orchestrator import SystemELA
from api.rozhranie.api import APIRozhranie


def vytvor_system(koren: str | Path | None = None, testovaci_rezim: bool = False) -> SystemELA:
    return SystemELA(Path(koren) if koren else None, testovaci_rezim=testovaci_rezim)


def vytvor_api(system: SystemELA) -> APIRozhranie:
    def _spracuj(obsah: str, relacia: str, extra: dict[str, Any] | None = None):
        extra = extra or {}
        vys = system.spracuj_pozadavku(
            obsah,
            identifikator_relacie=relacia,
            typ_vstupu=extra.get("typ_vstupu", "text"),
            metadata=extra.get("metadata"),
            schvalene=bool(extra.get("schvalene", False)),
            navrhni_zapis=bool(extra.get("navrhni_zapis", False)),
        )
        return vys.ako_slovnik()
    return APIRozhranie(_spracuj)
