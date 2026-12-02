"""Jednoduchá autorizácia – lokálny bezpečný režim."""
from __future__ import annotations

import threading
from dataclasses import dataclass
from typing import Any


@dataclass
class VysledokAutorizacie:
    povolene: bool
    dovod: str
    identita: str = "lokalny_pouzivatel"


class Autorizacia:
    def __init__(self, vyzadovat_token: bool = False, platne_tokeny: set[str] | None = None) -> None:
        self.vyzadovat_token = vyzadovat_token
        self.platne_tokeny = set(platne_tokeny or [])
        self._lock = threading.RLock()

    def over(self, token: str | None, identifikator_relacie: str) -> VysledokAutorizacie:
        # Lokálny režim: ak sa nevyžaduje token, dôveruj lokálnej relácii v rámci procesu
        with self._lock:
            vyzadovat = self.vyzadovat_token
            platne = set(self.platne_tokeny)
        if not vyzadovat:
            if not identifikator_relacie:
                return VysledokAutorizacie(False, "Chýba identifikátor relácie.")
            return VysledokAutorizacie(True, "Lokálna autorizácia OK.", identifikator_relacie)
        if not token:
            return VysledokAutorizacie(False, "Vyžaduje sa autentifikačný token.")
        if token in platne:
            return VysledokAutorizacie(True, "Token akceptovaný.", identifikator_relacie or "token_user")
        return VysledokAutorizacie(False, "Neplatný token.")
