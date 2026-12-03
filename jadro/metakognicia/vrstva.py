"""Metakognitívna vrstva."""
from __future__ import annotations

import threading
from dataclasses import dataclass, field
from typing import Any

from jadro.spolocne.udalosti import SberacUdalosti
from jadro.spolocne.kontrakty import novy_id, teraz_iso


@dataclass
class HodnotenieKvality:
    identifikator: str
    istota: float
    neistota: float
    potrebuje_dalsie_spracovanie: bool
    potrebuje_vstup: bool
    rozpory: list[str] = field(default_factory=list)
    nedostatky: list[str] = field(default_factory=list)
    odporucania: list[str] = field(default_factory=list)
    cas: str = field(default_factory=teraz_iso)


class MetakognitivnaVrstva:
    def __init__(self, udalosti: SberacUdalosti | None = None) -> None:
        self.udalosti = udalosti or SberacUdalosti()
        self._historia: list[dict[str, Any]] = []
        self._lock = threading.RLock()

    def vyhodnot(self, vysledok_kognicie: Any, kontext: dict[str, Any] | None = None) -> HodnotenieKvality:
        kontext = dict(kontext or {})
        neistota = float(getattr(vysledok_kognicie, "neistota", 0.5))
        kandidati = getattr(vysledok_kognicie, "kandidati", []) or []
        poznamky = list(getattr(vysledok_kognicie, "poznamky", []) or [])

        rozpory: list[str] = []
        nedostatky: list[str] = []
        odporucania: list[str] = []

        # Kontrola rozporných kandidátov (veľmi odlišné skóre/obsah pri nízkom rozdiele)
        if len(kandidati) >= 2:
            skore_sorted = sorted([c.skore for c in kandidati], reverse=True)
            if skore_sorted[0] - skore_sorted[1] < 0.1 and skore_sorted[0] > 0:
                rozpory.append("Kandidáti interpretácie majú podobné skóre; možná nejednoznačnosť.")
                neistota = min(1.0, neistota + 0.15)

        # Kontrola protichodných skúseností z dlhodobej pamäte
        skusenosti = list(kontext.get("relevantne_skusenosti") or []) or list((getattr(vysledok_kognicie, "kontext", {}) or {}).get("pouzite_skusenosti") or [])
        stavy_skusenosti = {str(s.get("stav_poznatku", "")) for s in skusenosti}
        if "konfliktny" in stavy_skusenosti or ("potvrdene" in stavy_skusenosti and "spochybnene" in stavy_skusenosti):
            rozpory.append("Predchádzajúce skúsenosti sú protichodné; vyžaduje sa opatrná interpretácia.")
            neistota = min(1.0, neistota + 0.1)
            odporucania.append("Zohľadniť protichodné skúsenosti a neprezentovať hypotézy ako potvrdené fakty.")

        # Nedostatok informácií
        rep = getattr(vysledok_kognicie, "reprezentacia", None)
        obsah = getattr(rep, "normalizovany_obsah", "") if rep else ""
        if not obsah or obsah.startswith("["):
            nedostatky.append("Chýba zrozumiteľný obsah vstupu.")
            neistota = min(1.0, neistota + 0.2)

        if neistota > 0.7:
            odporucania.append("Vyžiadať doplňujúce informácie alebo potvrdenie.")
        if rozpory and "Zohľadniť protichodné skúsenosti" not in " ".join(odporucania):
            odporucania.append("Vykonať ďalšie spracovanie na vyriešenie nejednoznačnosti.")
        if not kandidati:
            nedostatky.append("Neboli vytvorené kandidátske interpretácie.")
            odporucania.append("Opakovať kognitívne spracovanie.")

        istota = max(0.0, min(1.0, 1.0 - neistota))
        hodnotenie = HodnotenieKvality(
            identifikator=novy_id("meta"),
            istota=istota,
            neistota=neistota,
            potrebuje_dalsie_spracovanie=bool(rozpory and neistota > 0.5),
            potrebuje_vstup=bool(neistota > 0.75 or (nedostatky and not obsah)),
            rozpory=rozpory,
            nedostatky=nedostatky,
            odporucania=odporucania,
        )

        zaznam = {
            "id": hodnotenie.identifikator,
            "istota": istota,
            "neistota": neistota,
            "potrebuje_dalsie_spracovanie": hodnotenie.potrebuje_dalsie_spracovanie,
            "potrebuje_vstup": hodnotenie.potrebuje_vstup,
            "rozpory": list(hodnotenie.rozpory),
            "cas": hodnotenie.cas,
            "kontext_keys": list(kontext.keys()),
            "pocet_skusenosti": len(skusenosti),
        }
        with self._lock:
            self._historia.append(zaznam)
        self.udalosti.zapis(
            "metakognicia.hodnotenie",
            "metakognitivna_vrstva",
            istota=istota,
            neistota=neistota,
            potrebuje_vstup=hodnotenie.potrebuje_vstup,
        )
        return hodnotenie

    def zaznamenaj_vysledok(self, uspesne: bool, detail: dict[str, Any] | None = None) -> None:
        with self._lock:
            self._historia.append({"typ": "vysledok", "uspesne": uspesne, "detail": detail or {}, "cas": teraz_iso()})
        self.udalosti.zapis("metakognicia.vysledok", "metakognitivna_vrstva", uspesne=uspesne)

    @property
    def historia(self) -> list[dict[str, Any]]:
        with self._lock:
            return list(self._historia)
