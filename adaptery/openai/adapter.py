"""OpenAI adaptér – pripravený, ale predvolene vypnutý. Žiadne kľúče, žiadne volania."""
from __future__ import annotations

import os
from typing import Any

from adaptery.model_externy.rozhranie import PoskytovatelModelu, PoziadavkaNaModel, OdpovedModelu


class OpenAIAdapter(PoskytovatelModelu):
    nazov = "openai"

    def __init__(self, povolene: bool = False, api_kluc: str | None = None, model: str = "gpt-4o-mini") -> None:
        # Kľúč sa nikdy neukladá natvrdo; môže prísť z env, ale adaptér je predvolene vypnutý
        self._povolene = bool(povolene)
        self._api_kluc = api_kluc or os.environ.get("OPENAI_API_KEY")
        self._model = model

    def je_povoleny(self) -> bool:
        return self._povolene and bool(self._api_kluc)

    def odosli(self, poziadavka: PoziadavkaNaModel) -> OdpovedModelu:
        if not self.je_povoleny():
            return OdpovedModelu(
                uspesna=False,
                obsah="",
                kod_chyby="EXTERNY_MODEL_VYPNUTY",
                metadata={"dovod": "Externé modely sú predvolene vypnuté alebo chýba konfigurácia (bez kľúča).", "model": self._model},
            )
        # Bezpečnostná príprava: skutočné volanie nie je aktivované v tomto behu
        return OdpovedModelu(
            uspesna=False,
            obsah="",
            kod_chyby="NEAKTIVOVANE",
            metadata={"info": "Integrácia pripravená; aktivácia vyžaduje explicitnú konfiguráciu a autorizáciu."},
        )
