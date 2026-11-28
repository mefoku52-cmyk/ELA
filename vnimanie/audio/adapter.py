"""
Vstupný adaptér pre audio.

Pripravuje zvukové dáta na vytvorenie štandardnej žiadosti.
Overuje metadáta a odovzdáva referenciu na zvukové dáta.

Pozor: tento adaptér pripravuje dáta pre ďalšie spracovanie.
Samotné rozpoznávanie reči nie je implementované v tomto module.
Rozpoznávanie reči zaisťuje adaptér v adaptery/rozpoznavanie_reci/.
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


class AudioAdapter:
    """
    Adaptér pre zvukový vstup.

    Prijíma popis a metadáta zvukových dát, overuje ich
    a vytvára štandardizovanú žiadosť typu AUDIO.

    Tento adaptér nevykonáva rozpoznávanie reči ani analýzu
    zvuku. Iba pripravuje štandardnú správu pre ďalšie
    spracovanie.
    """

    def __init__(self) -> None:
        self._tvorca = TvorcaZiadosti()

    def spracuj(
        self,
        identifikator_relacie: str,
        popis: str,
        media: MediaMetadata,
    ) -> ZiadostPouzivatela:
        over_media_metadata(media, TypVstupu.AUDIO.value)
        return self._tvorca.vytvor_audio_ziadost(
            identifikator_relacie,
            popis,
            media,
        )