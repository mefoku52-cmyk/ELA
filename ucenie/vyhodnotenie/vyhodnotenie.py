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
    stav_ciela: str = "neoverene"
    zdroj_overenia_ciela: str | None = None


class Vyhodnotovac:
    def vyhodnot(
        self,
        uspesne_kroky: int,
        celkove_kroky: int,
        neistota: float = 0.0,
        zamietnuta_akcia: bool = False,
        vykonanie_uspesne: bool | None = None,
        overenie_ciela: bool | None = None,
        zdroj_overenia_ciela: str | None = None,
        **extra: Any,
    ) -> VysledokEvaluacie:
        celkove_kroky = max(1, celkove_kroky)
        pomer = uspesne_kroky / celkove_kroky
        poznamky: list[str] = []
        if neistota > 0.6:
            poznamky.append("Vysoká neistota interpretácie.")
        if zamietnuta_akcia:
            poznamky.append("Akcia bola bezpečnostne zamietnutá (očakávané pri negatívnom scenári).")
        stav_ciela = "neoverene"
        zdroj_ciela = None
        if type(overenie_ciela) is bool and isinstance(zdroj_overenia_ciela, str) and zdroj_overenia_ciela.strip():
            stav_ciela = "splnene" if overenie_ciela else "nesplnene"
            zdroj_ciela = zdroj_overenia_ciela.strip()
        else:
            poznamky.append("Splnenie cieľa nie je doložené overením a jeho zdrojom.")
        uspesnost_spracovania = pomer >= 0.6 and not (neistota > 0.9)
        if vykonanie_uspesne is False:
            uspesnost_spracovania = False
            poznamky.append("Vykonanie akcie zlyhalo; spracovanie sa nepovažuje za úspešné.")
        metriky = {
            **extra,
            "uspesne_kroky": uspesne_kroky,
            "celkove_kroky": celkove_kroky,
            "pomer_uspechu": round(pomer, 4),
            "neistota": neistota,
            "uspesnost_spracovania": uspesnost_spracovania,
            "stav_ciela": stav_ciela,
            "zdroj_overenia_ciela": zdroj_ciela,
            "vykonanie_uspesne": vykonanie_uspesne,
            "zamietnuta_akcia": zamietnuta_akcia,
        }
        return VysledokEvaluacie(
            identifikator=novy_id("eval"),
            uspesnost=uspesnost_spracovania,
            metriky=metriky,
            poznamky=poznamky,
            stav_ciela=stav_ciela,
            zdroj_overenia_ciela=zdroj_ciela,
        )

    def vyhodnot_spatnu_vazbu(self, hodnotenie: str, komentar: str = "", ciel_obsah: str = "") -> VysledokEvaluacie:
        h = (hodnotenie or "").strip().lower()
        if h in ("pozitivne", "positive", "kladne"):
            uspesnost = True
            delta = 0.15
            stav_ciela = "splnene"
            poznamky = ["Pozitívna spätná väzba podporuje poznatok."]
        elif h in ("negativne", "negative", "zaporne"):
            uspesnost = False
            delta = -0.15
            stav_ciela = "nesplnene"
            poznamky = ["Negatívna spätná väzba spochybňuje poznatok."]
        else:
            uspesnost = False
            delta = 0.0
            stav_ciela = "neoverene"
            poznamky = ["Neutrálna alebo nejasná spätná väzba."]
        if komentar:
            poznamky.append(f"Dôvod: {komentar}")
        metriky = {
            "typ_spatnej_vazby": h or "nezname",
            "delta_doveryhodnosti_navrh": delta,
            "ciel_obsah": ciel_obsah[:200] if ciel_obsah else "",
            "stav_ciela": stav_ciela,
            "zdroj_overenia_ciela": "spatna_vazba_pouzivatela" if stav_ciela != "neoverene" else None,
        }
        return VysledokEvaluacie(
            identifikator=novy_id("eval"),
            uspesnost=uspesnost,
            metriky=metriky,
            poznamky=poznamky,
            stav_ciela=stav_ciela,
            zdroj_overenia_ciela=metriky["zdroj_overenia_ciela"],
        )
