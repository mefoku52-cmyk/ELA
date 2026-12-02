"""API rozhranie s autorizáciou a validáciou."""
from __future__ import annotations

import threading
from dataclasses import dataclass, field
from typing import Any, Callable

from jadro.spolocne.kontrakty import novy_id, teraz_iso
from api.validacia.validator import validuj_pozadavku
from api.autorizacia.autorizacia import Autorizacia


@dataclass
class APIOdpoved:
    uspesna: bool
    kod: int
    sprava: str
    data: Any = None
    identifikator: str = field(default_factory=lambda: novy_id("api"))

    def ako_slovnik(self) -> dict[str, Any]:
        return {"uspesna": self.uspesna, "kod": self.kod, "sprava": self.sprava, "data": self.data, "identifikator": self.identifikator}


class APIRozhranie:
    def __init__(self, spracuj_callback: Callable[[str, str, dict[str, Any] | None], Any], autorizacia: Autorizacia | None = None) -> None:
        self._spracuj = spracuj_callback
        self.autorizacia = autorizacia or Autorizacia()
        self._pocitadlo: dict[str, int] = {}
        self.limit_na_relaciu = 100
        self._lock = threading.RLock()

    def poziadavka(self, obsah: str, identifikator_relacie: str = "lokalna", typ_vstupu: str = "text", token: str | None = None, metadata: dict[str, Any] | None = None, schvalene: bool = False) -> APIOdpoved:
        # Autentifikácia/autorizácia (lokálny režim: dôveryhodná relácia bez tokenu, ale s kontrolou)
        auth = self.autorizacia.over(token, identifikator_relacie)
        if not auth.povolene:
            return APIOdpoved(False, 401 if token else 403, auth.dovod)

        # Rate limit (jednoduchý)
        k = identifikator_relacie
        with self._lock:
            self._pocitadlo[k] = self._pocitadlo.get(k, 0) + 1
            prekroceny = self._pocitadlo[k] > self.limit_na_relaciu
        if prekroceny:
            return APIOdpoved(False, 429, "Prekročený limit požiadaviek pre reláciu.")

        # Validácia
        ok, chyba = validuj_pozadavku(obsah, typ_vstupu)
        if not ok:
            return APIOdpoved(False, 400, chyba)

        # Approval cannot be asserted by an untrusted client payload. The runtime is
        # currently read-only; any claimed approval is rejected until a trusted flow exists.
        if schvalene:
            return APIOdpoved(False, 403, "Schválenie musí pochádzať z dôveryhodného autorizačného toku.")

        try:
            vysledok = self._spracuj(obsah, identifikator_relacie, {"typ_vstupu": typ_vstupu, "metadata": metadata or {}, "schvalene": False})
            return APIOdpoved(True, 200, "OK", vysledok)
        except Exception:
            return APIOdpoved(False, 500, "Interná chyba spracovania požiadavky.")
