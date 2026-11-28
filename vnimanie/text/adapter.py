"""
Vstupný adaptér pre text.

Normalizuje textový vstup a odovzdáva ho do používateľského
rozhrania vo forme štandardnej žiadosti.
"""
from __future__ import annotations

from pouzivatelske_rozhranie.model_sprav import ZiadostPouzivatela
from pouzivatelske_rozhranie.overenie_vstupov import over_text
from pouzivatelske_rozhranie.tvorba_ziadosti import TvorcaZiadosti


class TextovyAdapter:
    """
    Adaptér pre textový vstup.

    Prijíma surový text, overí ho a vytvorí štandardizovanú
    žiadosť. Toto je jediný vstupný typ, ktorý je plne
    funkčný bez externých závislostí.
    """

    def __init__(self) -> None:
        self._tvorca = TvorcaZiadosti()

    def spracuj(
        self,
        identifikator_relacie: str,
        text: str,
    ) -> ZiadostPouzivatela:
        overeny_text = over_text(text)
        return self._tvorca.vytvor_textovu_ziadost(
            identifikator_relacie,
            overeny_text,
        )