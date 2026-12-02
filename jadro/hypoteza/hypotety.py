"""Hypotézný módel: generovanie a hodnotenie interpratácií vstupných údajov.

Tento modul poskytuje schopnosť:
- Generovať candidate interpratácie na základe kognitívnych výstupov
- hodnotať ich na základe sebamodelácie, neurity a zhody s cieľami
- udržiavať hierarchiu pravdepodobností
- integruje sa s vrstvou pozornosti na selekciu najrelevantnejších hypotéz

Kľúčové charakteristiky:
- Výpočet skóre = priorita * (1 - λ * neistota) * zhoda_s_cieľom
- Sebamodeláže zabezpečená cez metadata z metakognície
- Dynamická aktualizácia pravdepodobností na základe nových zistení
"""

from __future__ import annotations

import threading
from collections import deque
from dataclasses import dataclass, field
from typing import Iterable, Optional, Tuple

from jadro.spolocne.kontrakty import novy_id
from jadro.spolocne.udalosti import SberacUdalosti
from jadro.pozornost.pozornost import PolozkaPozornosti, VysledokPozornosti, MechanizmusPozornosti, CielovaFunkcia


@dataclass
class HypotetickyVysledok:
    """Výsledok hodnotenia jednej hypotézy."""
    identifikator: str
    obsah: str
    priorita: float
    neistota: float
    zhoda_s_cieľom: float
    skore: float
    zdroj: str = "kognicia"
    dôvod: str = ""


@dataclass
class KonfiguráciaHypotéz:
    """Konfiguračné parametry pre hypotézny módel."""
    kapacita_hypotéz: int = 5
    lambda_neistota: float = 0.5
    minimalne_skore: float = 0.1
    max_iterácií: int = 10


class HypotetickyModul:
    """Hypotézny módel: generovanie a hodnotenie interpratácií vstupných údajov.

    Táto vrstva:
    - Generuje candidate interpratácie na základe kognitívnych výstupov
    - hodnotať ich na základe sebamodelácie, neurity a zhody s cieľmi
    - udržiava hierarchiu pravdepodobností
    -integruje sa s vrstvou pozornosti na selekciu najrelevantnejších hypotéz
    """

    def __init__(
        self,
        kapacita_hypotéz: int = 5,
        lambda_neistota: float = 0.5,
        udalosti: Optional[SberacUdalosti] = None,
    ) -> None:
        self.kapacita_hypotéz = int(kapacita_hypotéz)
        self.lambda_neistota = max(0.0, min(1.0, lambda_neistota))
        self.minimalne_skore = 0.1
        self.udalosti = udalosti or SberacUdalosti()
        self._historia_hypotéz: deque = deque(maxlen=20)
        self._pravdepodobnosti: dict[str, float] = {}
        self._lock = threading.RLock()

    def generuj_hypotézy(
        self, kog_resultat, cil: Optional[CielovaFunkcia] = None) -> Tuple[list[HypotetickyVysledok], list[HypotetickyVysledok]]:
        """Generuje candidate interpratácie na základe výsledku kognice.

        Parametre
        ----------
        kog_resultat: Výsledok kognitívneho spracovania
        cil: Aktuálny cieľ pre prioritizáciu

        Výsledok
        --------
        Tuple[list[HypotetickyVysledok], list[HypotetickyVysledok]]
            Zoznam vyhládenych a odložených hypotéz.
        """
        # Základné informácie z kognice
        neistota = float(getattr(kog_resultat, "neistota", 0.5))
        kandidati = getattr(kog_resultat, "kandidati", []) or []
        reprezentacia = getattr(kog_resultat, "reprezentacia", None)
        obsah = getattr(reprezentacia, "normalizovany_obsah", "") if reprezentacia else ""

        # Generovanie candidate z kognitívnych kandidátov
        vyhladne_hypotézy: list[HypotetickyVysledok] = []
        odlozene_hypotézy: list[HypotetickyVysledok] = []

        for kandidat in kandidati:
            # Vytvorenie hypotézy z kandidáta
            hyp_identifikator = kandidat.identifikator if hasattr(kandidat, "identifikator") else novy_id("hyp")
            hyp_obsah = getattr(kandidat, "obsah", "") or obsah
            hyp_priorita = getattr(kandidat, "skore", 0.5)

            # Výpočet zhody s cieľom
            zhoda = 1.0
            if cil is not None:
                # Simple keyword matching
                hyp_lower = hyp_obsah.lower()
                cil_lower = cil.funkcia.lower()
                if cil_lower in ["hľadaj", "search"]:
                    zhoda = 0.8 if any(kw in hyp_lower for kw in ["hľada", "find", "search"]) else 0.3
                elif cil_lower in ["overuj", "validate"]:
                    zhoda = 0.8 if any(kw in hyp_lower for kw in ["over", "kontrol", "verify"]) else 0.3
                elif cil_lower in ["maximizuj"]:
                    zhoda = 0.8 if any(kw in hyp_lower for kw in ["max", "zvýš", "optimal"]) else 0.3

            # Výpočet neurity príspevku
            úprava_neistoty = 1.0 - self.lambda_neistota * max(0.0, min(1.0, kandidat.neistota if hasattr(kandidat, "neistota") else neistota))

            # Výpočet konečného skóre
            skore = hyp_priorita * zhoda * úprava_neistoty

            hyp = HypotetickyVysledok(
                identifikator=hyp_identifikator,
                obsah=hyp_obsah,
                priorita=hyp_priorita,
                neistota=neistota,
                zhoda_s_cieľom=zhoda,
                skore=round(skore, 4),
                zdroj="kognicia",
                dôvod="Generované z kandidátov kognície",
            )

            if skore >= self.minimalne_skore:
                vyhladne_hypotézy.append(hyp)
            else:
                odlozene_hypotézy.append(hyp)

        # Selekcia podľa kapacity
        vyhladne_hypotézy.sort(key=lambda h: h.skore, reverse=True)
        vyhladne_hypotézy = vyhladne_hypotézy[: self.kapacita_hypotéz]

        # Uloženie do histórie
        with self._lock:
            self._historia_hypotéz.append({
                "generované": len(vyhladne_hypotézy),
                "odlozene": len(odlozene_hypotézy),
                "průměrné_skóre": sum(h.skore for h in vyhladne_hypotézy) / max(1, len(vyhladne_hypotézy)),
            })

        return vyhladne_hypotézy, odlozene_hypotézy

    def hodnoti_hypotézy(
        self, hypotézy: list[HypotetickyVysledok], cil: Optional[CielovaFunkcia] = None
    ) -> list[HypotetickyVysledok]:
        """Hodnotí a třídí hypotézy na základe nových zistení.

        Parametre
        ----------
        hypotézy: Seznam hypotéz k hodnotení
        cil: Aktuálny cieľ pre prioritizaci

        Výsledup
        --------
        list[HypotetickyVysledok] - Seznam hodnotených a seřazených hypotéz
        """
        for hyp in hypotézy:
            # Aktualizace neurity na základě nových informací
            if cil is not None:
                hyp.zhoda_s_cieľom = min(1.0, hyp.zhoda_s_cieľom + 0.1 if cil.funkcia == "hľadaj" else hyp.zhoda_s_cieľom)

            # Oprava neurity na základě zhody
            if hyp.zhoda_s_cieľom > 0.7:
                hyp.neistota = max(0.0, hyp.neistota - 0.05)
            elif hyp.zhoda_s_cieľom < 0.3:
                hyp.neistota = min(1.0, hyp.neistota + 0.05)

            # Oprava skóre
            hyp.skore = round(hyp.priorita * hyp.zhoda_s_cieľom * (1.0 - self.lambda_neistota * hyp.neistota), 4)

        # Seřazení podle skóre
        hypotézy.sort(key=lambda h: h.skore, reverse=True)

        return hypotézy

    def get_best_hypoteka(self, hypotézy: list[HypotetickyVysledok]) -> Optional[HypotetickyVysledok]:
        """Vrací nejlepší hypotézu z seznamu."""
        if not hypotézy:
            return None
        return hypotézy[0]

    def get_top_n_hypotéz(self, hypotézy: list[HypotetickyVysledok], n: int = 3) -> list[HypotetickyVysledok]:
        """Vrací top N hypotéz podle skóre."""
        return hypotézy[: min(n, len(hypotézy))]

    @property
    def historia(self) -> list:
        with self._lock:
            return list(self._historia_hypotéz)