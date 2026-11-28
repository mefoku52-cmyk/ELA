"""Evaluácia výsledkov."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from jadro.spolocne.kontrakty import novy_id, teraz_iso


@dataclass
class VysledokEvaluacie:
    identifikator: str
    uspesnost: bool
    metriky: dict[str, Any] = field(default_factory=dict)
    poznamky: list[str] = field(default_factory=list)
    cas: str = field(default_factory=teraz_iso)


class Vyhodnotovac:
    def vyhodnot(self, uspesne_kroky: int, celkove_kroky: int, neistota: float = 0.0, zamietnuta_akcia: bool = False, **extra: Any) -> VysledokEvaluacie:
        celkove_kroky = max(1, celkove_kroky)
        pomer = uspesne_kroky / celkove_kroky
        poznamky: list[str] = []
        if neistota > 0.6:
            poznamky.append("Vysoká neistota interpretácie.")
        if zamietnuta_akcia:
            poznamky.append("Akcia bola bezpečnostne zamietnutá (očakávané pri negatívnom scenári).")
        metriky = {
            "uspesne_kroky": uspesne_kroky,
            "celkove_kroky": celkove_kroky,
            "pomer_uspechu": round(pomer, 4),
            "neistota": neistota,
            **extra,
        }
        return VysledokEvaluacie(
            identifikator=novy_id("eval"),
            uspesnost=pomer >= 0.6 and not (neistota > 0.9),
            metriky=metriky,
            poznamky=poznamky,
        )

    def vyhodnot_spatnu_vazbu(self, hodnotenie: str, komentar: str = "", ciel_obsah: str = "") -> VysledokEvaluacie:
        h = (hodnotenie or "").strip().lower()
        if h in ("pozitivne", "positive", "kladne"):
            uspesnost = True
            delta = 0.15
            poznamky = ["Pozitívna spätná väzba podporuje poznatok."]
        elif h in ("negativne", "negative", "zaporne"):
            uspesnost = False
            delta = -0.15
            poznamky = ["Negatívna spätná väzba spochybňuje poznatok."]
        else:
            uspesnost = False
            delta = 0.0
            poznamky = ["Neutrálna alebo nejasná spätná väzba."]
        if komentar:
            poznamky.append(f"Dôvod: {komentar}")
        metriky = {
            "typ_spatnej_vazby": h or "nezname",
            "delta_doveryhodnosti_navrh": delta,
            "ciel_obsah": ciel_obsah[:200] if ciel_obsah else "",
        }
        return VysledokEvaluacie(
            identifikator=novy_id("eval"),
            uspesnost=uspesnost,
            metriky=metriky,
            poznamky=poznamky,
        )
