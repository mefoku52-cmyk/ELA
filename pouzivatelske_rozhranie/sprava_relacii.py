from __future__ import annotations

import uuid

from .chyby import RelaciaUkoncena
from .model_sprav import StavRozhrania


class SpravcaRelacie:
    def __init__(self, identifikator: str | None = None) -> None:
        self.identifikator = identifikator or str(uuid.uuid4())
        self.stav = StavRozhrania.PRIPRAVENE
        self.posledna_ziadost = None
        self.posledna_odpoved = None

    def over_aktivitu(self) -> None:
        if self.stav == StavRozhrania.UKONCENE:
            raise RelaciaUkoncena(
                "Pouzivatelska relacia je ukoncena."
            )

    def zaznamenaj_ziadost(self, ziadost) -> None:
        self.over_aktivitu()
        self.posledna_ziadost = ziadost
        self.posledna_odpoved = None
        self.stav = StavRozhrania.CAKA_NA_ODPOVED

    def zaznamenaj_odpoved(self, odpoved) -> None:
        self.over_aktivitu()
        self.posledna_odpoved = odpoved
        self.stav = (
            StavRozhrania.DOKONCENE
            if odpoved.uspesna
            else StavRozhrania.CHYBA
        )

    def ukonci(self) -> None:
        self.stav = StavRozhrania.UKONCENE
        self.posledna_ziadost = None
        self.posledna_odpoved = None

    def stav_relacie(self) -> dict[str, str | None]:
        return {
            "identifikator_relacie": self.identifikator,
            "stav": self.stav.value,
            "posledna_ziadost": (
                self.posledna_ziadost.identifikator
                if self.posledna_ziadost
                else None
            ),
        }
