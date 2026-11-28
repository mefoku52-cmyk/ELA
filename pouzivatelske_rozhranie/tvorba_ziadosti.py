from __future__ import annotations

import uuid
from datetime import datetime, timezone

from .model_sprav import ZiadostPouzivatela, MediaMetadata, TypVstupu
from .overenie_vstupov import over_text, over_media_metadata


class TvorcaZiadosti:
    @staticmethod
    def aktualny_cas() -> str:
        return datetime.now(timezone.utc).isoformat()

    def vytvor_textovu_ziadost(
        self,
        identifikator_relacie: str,
        obsah: str,
    ) -> ZiadostPouzivatela:
        overeny_obsah = over_text(obsah)

        return ZiadostPouzivatela(
            identifikator=str(uuid.uuid4()),
            identifikator_relacie=identifikator_relacie,
            cas_vytvorenia=self.aktualny_cas(),
            typ_vstupu=TypVstupu.TEXT.value,
            obsah=overeny_obsah,
        )

    def vytvor_audio_ziadost(
        self,
        identifikator_relacie: str,
        popis: str,
        media: MediaMetadata,
    ) -> ZiadostPouzivatela:
        """
        Vytvorí žiadosť so zvukovým vstupom.

        Popis je voliteľný textový sprievodný obsah (môže byť prázdny
        reťazec, ale nesmie byť None). Media obsahuje metadáta
        a referenciu na zvukové dáta.
        """
        overeny_popis = over_text(popis) if popis else ""
        over_media_metadata(media, TypVstupu.AUDIO.value)

        return ZiadostPouzivatela(
            identifikator=str(uuid.uuid4()),
            identifikator_relacie=identifikator_relacie,
            cas_vytvorenia=self.aktualny_cas(),
            typ_vstupu=TypVstupu.AUDIO.value,
            obsah=overeny_popis,
            media=media,
        )

    def vytvor_obrazovu_ziadost(
        self,
        identifikator_relacie: str,
        popis: str,
        media: MediaMetadata,
    ) -> ZiadostPouzivatela:
        """
        Vytvorí žiadosť s obrazovým vstupom.

        Popis je voliteľný textový sprievodný obsah. Media obsahuje
        metadáta a referenciu na obrazové dáta.
        """
        overeny_popis = over_text(popis) if popis else ""
        over_media_metadata(media, TypVstupu.IMAGE.value)

        return ZiadostPouzivatela(
            identifikator=str(uuid.uuid4()),
            identifikator_relacie=identifikator_relacie,
            cas_vytvorenia=self.aktualny_cas(),
            typ_vstupu=TypVstupu.IMAGE.value,
            obsah=overeny_popis,
            media=media,
        )
