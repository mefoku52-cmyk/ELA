"""Bezpečnostný runtime – centrálna kontrola všetkých akcií."""
from __future__ import annotations

import threading
from dataclasses import dataclass, field
from typing import Any

from bezpecnost.ochrana_akcii.politika_akcii import rozhodni_o_akcii, Rozhodnutie
from bezpecnost.nudzove_zastavenie.stav import StavNudzovehoZastavenia
from jadro.spolocne.udalosti import SberacUdalosti
from jadro.spolocne.kontrakty import novy_id, teraz_iso


@dataclass
class VysledokKontroly:
    povolene: bool
    dovod: str
    vyzaduje_schvalenie: bool = False
    schvalene: bool = False
    audit_id: str = field(default_factory=lambda: novy_id("audit"))


class BezpecnostnyRuntime:
    def __init__(self, konfiguracia: Any = None, udalosti: SberacUdalosti | None = None) -> None:
        self.udalosti = udalosti or SberacUdalosti()
        self.nudzove = StavNudzovehoZastavenia()
        bezp = getattr(konfiguracia, "bezpecnost", None)
        self.externe_modely = bool(getattr(bezp, "externe_modely", False)) if bezp else False
        self.hardverove_akcie = bool(getattr(bezp, "hardverove_akcie", False)) if bezp else False
        self.vyzadovat_schvalenie = bool(getattr(bezp, "vyzadovat_schvalenie_akcie", True)) if bezp else True
        # Načítanie z konfigurácie - ak nie je k dispozícii, predvolene True
        sec = getattr(konfiguracia, "bezpecnost", None)
        self.rezim_len_na_citanie = bool(getattr(sec, "rezim_len_na_citanie", True)) if sec else True
        self._audit: list[dict[str, Any]] = []
        self._lock = threading.RLock()

    def skontroluj_akciu(self, typ_akcie: str, parametre: dict[str, Any] | None = None, schvalene: bool = False) -> VysledokKontroly:
        parametre = dict(parametre or {})
        if self.nudzove.je_aktivne:
            vys = VysledokKontroly(False, "Núdzové zastavenie je aktívne.", False, False)
            self._zaznamenaj(typ_akcie, parametre, vys)
            return vys

        # Blokuj externé/hardvérové bez ohľadu na požiadavku ak je vypnuté v config
        rozhodnutie: Rozhodnutie = rozhodni_o_akcii(
            typ_akcie,
            externe_modely=self.externe_modely,
            hardverove_akcie=self.hardverove_akcie,
            vyzadovat_schvalenie_akcie=self.vyzadovat_schvalenie,
            schvalene=schvalene,
            rezim_len_na_citanie=self.rezim_len_na_citanie,
        )
        vyzaduje = self.vyzadovat_schvalenie and typ_akcie in {"zapis", "hardver", "externy_model"}
        vys = VysledokKontroly(
            povolene=rozhodnutie.povolene,
            dovod=rozhodnutie.dovod,
            vyzaduje_schvalenie=vyzaduje and not schvalene,
            schvalene=schvalene,
        )
        self._zaznamenaj(typ_akcie, parametre, vys)
        self.udalosti.zapis("bezpecnost.kontrola", "bezpecnostny_runtime", typ_akcie=typ_akcie, povolene=vys.povolene, dovod=vys.dovod)
        return vys

    def aktivuj_nudzove_zastavenie(self, dovod: str = "") -> None:
        self.nudzove.aktivuj(dovod)
        self.udalosti.zapis("bezpecnost.nudzove_zastavenie", "bezpecnostny_runtime", aktivne=True, dovod=dovod)

    def deaktivuj_nudzove_zastavenie(self) -> None:
        self.nudzove.deaktivuj()
        self.udalosti.zapis("bezpecnost.nudzove_zastavenie", "bezpecnostny_runtime", aktivne=False)

    def _zaznamenaj(self, typ_akcie: str, parametre: dict[str, Any], vys: VysledokKontroly) -> None:
        # Neukladať citlivé údaje
        bezpecne = {k: ("***" if any(s in k.lower() for s in ["heslo", "token", "kluc", "secret", "password", "api"]) else v) for k, v in parametre.items()}
        zaznam = {
            "id": vys.audit_id,
            "cas": teraz_iso(),
            "typ_akcie": typ_akcie,
            "parametre": bezpecne,
            "povolene": vys.povolene,
            "dovod": vys.dovod,
            "schvalene": vys.schvalene,
        }
        with self._lock:
            self._audit.append(zaznam)

    @property
    def audit(self) -> list[dict[str, Any]]:
        with self._lock:
            return list(self._audit)
