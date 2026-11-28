from __future__ import annotations

from collections.abc import Callable
from typing import Any

from .chyby import KomunikaciaNedostupna
from .model_sprav import ZiadostPouzivatela


PrenosovaFunkcia = Callable[[dict[str, Any]], str | dict[str, Any]]


class KlientKomunikacie:
    """
    Hranica medzi P0 a buducou komunikacnou branou P1.

    P0 nevytvara vlastne HTTP spojenie a nepredpoklada
    adresu servera. Prenosovu funkciu poskytne az adapter.
    """

    def __init__(
        self,
        prenos: PrenosovaFunkcia | None = None,
    ) -> None:
        self._prenos = prenos

    @property
    def je_pripojeny(self) -> bool:
        return self._prenos is not None

    def pripoj(self, prenos: PrenosovaFunkcia) -> None:
        if not callable(prenos):
            raise TypeError(
                "Prenos musi byt volatelna funkcia."
            )
        self._prenos = prenos

    def odpoj(self) -> None:
        self._prenos = None

    def odosli(
        self,
        ziadost: ZiadostPouzivatela,
    ) -> str | dict[str, Any]:
        if self._prenos is None:
            raise KomunikaciaNedostupna(
                "Komunikacny adapter P1 este nie je pripojeny."
            )

        return self._prenos(ziadost.ako_slovnik())
