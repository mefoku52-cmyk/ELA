"""
Vstupný adaptér pre obraz.

Pripravuje obrazové dáta na vytvorenie štandardnej žiadosti.
Overuje metadáta a odovzdáva referenciu na obrazové dáta.

Pozor: tento adaptér nevykonáva analýzu obrazu ani rozpoznávanie
objektov. Iba pripravuje štandardnú správu pre ďalšie spracovanie.
"""
from __future__ import annotations

from pouzivatelske_rozhranie.model_sprav import (
    MediaMetadata,
    ZiadostPouzivatela,
)
from pouzivatelske_rozhranie.overenie_vstupov import (
    over_media_metadata,
)
from pouzivatelske_rozhranie.tvorba_ziadosti import TvorcaZiadosti
from pouzivatelske_rozhranie.model_sprav import TypVstupu


class ObrazovyAdapter:
    """
    Adaptér pre obrazový vstup.

    Prijíma popis a metadáta obrazových dát, overuje ich
    a vytvára štandardizovanú žiadosť typu IMAGE.

    Tento adaptér nevykonáva analýzu obrazu. Iba pripravuje
    štandardnú správu pre ďalšie spracovanie.
    """

    def __init__(self) -> None:
        self._tvorca = TvorcaZiadosti()

    def spracuj(
        self,
        identifikator_relacie: str,
        popis: str,
        media: MediaMetadata,
    ) -> ZiadostPouzivatela:
        over_media_metadata(media, TypVstupu.IMAGE.value)
        return self._tvorca.vytvor_obrazovu_ziadost(
            identifikator_relacie,
            popis,
            media,
        )