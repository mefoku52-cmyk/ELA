from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from .chyby import (
    NeplatnaOdpoved,
    NesuladIdentifikatorov,
    NepodporovanaVerziaProtokolu,
)
from .model_sprav import MediaMetadata, OdpovedEla, VERZIA_PROTOKOLU


class SpracovatelOdpovedi:
    @staticmethod
    def aktualny_cas() -> str:
        return datetime.now(timezone.utc).isoformat()

    @staticmethod
    def nacitaj_slovnik(
        sprava: str | dict[str, Any],
    ) -> dict[str, Any]:
        if isinstance(sprava, str):
            try:
                data = json.loads(sprava)
            except json.JSONDecodeError as chyba:
                raise NeplatnaOdpoved(
                    "Odpoved neobsahuje platny JSON."
                ) from chyba
        elif isinstance(sprava, dict):
            data = sprava
        else:
            raise NeplatnaOdpoved(
                "Odpoved musi byt JSON alebo slovnik."
            )

        if not isinstance(data, dict):
            raise NeplatnaOdpoved(
                "Koren odpovede musi byt objekt."
            )

        return data

    @staticmethod
    def nacitaj_media(
        media_data: Any,
    ) -> MediaMetadata | None:
        """Načíta metadáta média zo slovníku odpovede."""
        if media_data is None:
            return None

        if not isinstance(media_data, dict):
            raise NeplatnaOdpoved(
                "Media metadata musia byt objekt alebo null."
            )

        identifikator_media = media_data.get("identifikator_media")
        mime_typ = media_data.get("mime_typ")
        velkost = media_data.get("velkost")
        referencia = media_data.get("referencia")

        if not isinstance(identifikator_media, str) or not identifikator_media.strip():
            raise NeplatnaOdpoved(
                "Identifikator media musi byt neprazdny retazec."
            )

        if not isinstance(mime_typ, str) or not mime_typ.strip():
            raise NeplatnaOdpoved(
                "MIME typ media musi byt neprazdny retazec."
            )

        if not isinstance(velkost, int) or velkost <= 0:
            raise NeplatnaOdpoved(
                "Velkost media musi byt kladne cele cislo."
            )

        if not isinstance(referencia, str) or not referencia.strip():
            raise NeplatnaOdpoved(
                "Referencia media musi byt neprazdny retazec."
            )

        return MediaMetadata(
            identifikator_media=identifikator_media.strip(),
            mime_typ=mime_typ.strip(),
            velkost=velkost,
            referencia=referencia.strip(),
        )

    def spracuj(
        self,
        sprava: str | dict[str, Any],
        ocakavany_identifikator: str,
    ) -> OdpovedEla:
        data = self.nacitaj_slovnik(sprava)

        if data.get("verzia_protokolu") != VERZIA_PROTOKOLU:
            raise NepodporovanaVerziaProtokolu(
                "Nepodporovana verzia komunikacneho protokolu."
            )

        identifikator = data.get("identifikator_ziadosti")

        if identifikator != ocakavany_identifikator:
            raise NesuladIdentifikatorov(
                "Odpoved nepatri k aktualnej poziadavke."
            )

        obsah = data.get("obsah")
        uspesna = data.get("uspesna")
        kod_chyby = data.get("kod_chyby")
        media = self.nacitaj_media(data.get("media"))

        if not isinstance(obsah, str):
            raise NeplatnaOdpoved(
                "Obsah odpovede musi byt text."
            )

        if not isinstance(uspesna, bool):
            raise NeplatnaOdpoved(
                "Pole uspesna musi byt logicka hodnota."
            )

        if kod_chyby is not None and not isinstance(kod_chyby, str):
            raise NeplatnaOdpoved(
                "Kod chyby musi byt text alebo null."
            )

        return OdpovedEla(
            identifikator_ziadosti=identifikator,
            cas_vytvorenia=self.aktualny_cas(),
            obsah=obsah,
            uspesna=uspesna,
            kod_chyby=kod_chyby,
            media=media,
        )
