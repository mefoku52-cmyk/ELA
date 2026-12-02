"""Kauzálny módel: identifikácia príčina-důsledkov v spracovaní údajov.

Tento modul poskytuje schopnosť:
- Identifikovať príčiny v kognitívnych výstupoch
- Sledovať dôsledky rozhodnutí
- Udržiavať časové vzťahy medzi udalosťami
- Integrovať s pozornosťou na relevantné kauzálne vzťahy

Kľúčové charakteristiky:
- Kauzálny graf: uzly =Entities, hrany = príčina-dôležitosť
- Časová priečinnosť: staršie udalosti môžu spôsobovať nové
- Intervenčná otázka: "Ak by sme X zmenili, zmenil by sa Y?"
- Integracia s sebamodeláciou na zmazovanie spurious korelácií
"""

from __future__ import annotations

import threading
from collections import defaultdict, deque
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple

from jadro.spolocne.kontrakty import novy_id
from jadro.spolocne.udalosti import SberacUdalosti
from jadro.hypoteza.hypotety import HypotetickyVysledok, HypotetickyModul


@dataclass
class KauzálnyUzol:
    """Uzol v kauzálnom grafu."""
    identifikator: str
    typ: str  # "entity", "koncept", "stav", "akcia"
    popis: str
    exponent: float = 1.0  # sila vplyvu


@dataclass
class KauzálnaHran:
    """Hranka v kauzálnom grafu representing príčina-důsledok."""
    identifikator: str
    zdroj: KauzálnyUzol
    cieľ: KauzálnyUzol
    sila: float  # 0.0 až 1.0, ako sila príčiny
    smer: str  # "forward" (zdroj → cieľ) alebo "backward"
    poznamek: str = ""
    popis: str = ""


@dataclass
class KauzálnyModel:
    """Kauzálny graf: struktúra príčina-důsledkov."""

    uzly: dict[str, KauzálnyUzol] = field(default_factory=dict)
    hrany: dict[str, KauzálnaHran] = field(default_factory=dict)
    časová_rea: dict[str, float] = field(default_factory=dict)  # časová značka udalostí

    def pridaj_uzol(self, uzol: KauzálnyUzol) -> None:
        self.uzly[uzol.identifikator] = uzol

    def pridaj_hranku(self, zdroj: str, cieľ: str, sila: float, smer: str, poznamek: str = "") -> None:
        identifikator = novy_id("edge")
        hranka = KauzálnaHran(
            identifikator=identifikator,
            zdroj=self.uzly.get(zdroj, KauzálnyUzol(identifikator=zdroj, typ="entity", popis=zdroj)),
            cieľ=self.uzly.get(cieľ, KauzálnyUzol(identifikator=cieľ, typ="entity", popis=cieľ)),
            sila=sila,
            smer=smer,
            poznamek=poznamek,
            popis=poznamek,
        )
        self.hrany[identifikator] =hranka
        # Upresnenie uzlov
        self.uzly[zdroj] = hranka.zdroj
        self.uzly[cieľ] = hranka.cieľ

    def get_causality_path(self, from_id: str, to_id: str) -> list[str] | None:
        """Nájde cestu medzi dvoma uzlami v kauzálnom grafu."""
        # Simple BFS search
        visited: Set[str] = set()
        queue: list[tuple[str, list[str]]] = [(from_id, [from_id])]

        while queue:
            current, path = queue.pop(0)
            if current == to_id:
                return path

            if current in visited:
                continue
            visited.add(current)

            for hranka_id, hranka in self.hrany.items():
                if hranka.zdroj.identifikator == current and current not in path:
                    new_path = path + [hranka.cieľ.identifikator]
                    queue.append((hranka.cieľ.identifikator, new_path))

        return None


class KauzálnyModul:
    """Kauzálny módel: identifikácia príčina-důsledkov v spracovaní údajov.

    Táto vrstva:
    - Identifikuje príčiny v kognitívnych výstupoch
    - Sleduje dôležitosť rozhodnutí
    - Udržiava časové vzťahy medzi udalosťmi
    - Integruje s sebamodeláciou na zmazovanie spurious korelácií
    """

    def __init__(self, udalosti: Optional[SberacUdalosti] = None) -> None:
        self.kauzálny_model = KauzálnyModel()
        self.udalosti = udalosti or SberacUdalosti()
        self.hypoteticky_modul: Optional[HypotetickyModul] = None
        self._pozorovanie_história: deque = deque(maxlen=20)
        self._lock = threading.RLock()

    def set_hypoteticky_modul(self, modul: HypotetickyModul) -> None:
        with self._lock:
            self.hypoteticky_modul = modul

    def zaznam_udalosti(self, identifikator: str, typ: str, popis: str, exponent: float = 1.0) -> None:
        """Zaznamene novú udalosť do kauzálneho modelu."""
        uzol = KauzálnyUzol(
            identifikator=identifikator,
            typ=typ,
            popis=popis,
            exponent=exponent,
        )
        with self._lock:
            self.kauzálny_model.pridaj_uzol(uzol)
            self._pozorovanie_história.append({
                "identifikator": identifikator,
                "typ": typ,
                "popis": popis,
                "čas": novy_id("time"),
            })

    def navrhn_príčinu(self, efektný_uzol: str, kandidáti: list[str]) -> Optional[str]:
        """Navrhol primárnu príčinu pre daný efektný uzol z kandidátov."""
        if not kandidáti:
            return None

        with self._lock:
            # Výpočet sila príčiny pre každého kandidáta
            najlepsie_príčina: Optional[str] = None
            najlepšia_hodnota: float = -1.0

            for kandidát in kandidáti:
                sila = 0.5
                for hranka in self.kauzálny_model.hrany.values():
                    if hranka.zdroj.identifikator == kandidát and hranka.cieľ.identifikator == efektný_uzol:
                        sila = max(sila, float(hranka.sila))
                if sila > najlepšia_hodnota:
                    najlepšia_hodnota = sila
                    najlepsie_príčina = kandidát

            return najlepsie_príčina

    def get_kauzálny_prehled(self) -> dict:
        """Vrátí prehľad celého kauzálneho modelu."""
        with self._lock:
            return {
                "počet_uzlov": len(self.kauzálny_model.uzly),
                "počet_hran": len(self.kauzálny_model.hrany),
                "uzly": {k: {"typ": u.typ, "popis": u.popis, "exponent": u.exponent} for k, u in self.kauzálny_model.uzly.items()},
                "hrany": {k: {"sila": h.sila, "smer": h.smer, "poznamek": h.poznamek, "popis": h.popis} for k, h in self.kauzálny_model.hrany.items()},
            }