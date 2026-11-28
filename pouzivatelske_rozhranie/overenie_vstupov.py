from __future__ import annotations

from .chyby import NeplatnyVstup
from .model_sprav import MediaMetadata, TypVstupu


MAXIMALNA_DLZKA_VSTUPU = 20_000

MAXIMALNA_VELKOST_AUDIA = 25 * 1024 * 1024  # 25 MB
MAXIMALNA_VELKOST_OBRAZKA = 10 * 1024 * 1024  # 10 MB

POVOLENE_AUDIO_MIME = frozenset({
    "audio/wav",
    "audio/mpeg",
    "audio/ogg",
    "audio/webm",
    "audio/mp4",
})

POVOLENE_OBRAZ_MIME = frozenset({
    "image/png",
    "image/jpeg",
    "image/webp",
    "image/gif",
    "image/bmp",
})


def over_text(hodnota: str) -> str:
    if not isinstance(hodnota, str):
        raise NeplatnyVstup(
            "Vstup musi byt textovy retazec."
        )

    obsah = hodnota.strip()

    if not obsah:
        raise NeplatnyVstup(
            "Prazdny vstup nie je povoleny."
        )

    if len(obsah) > MAXIMALNA_DLZKA_VSTUPU:
        raise NeplatnyVstup(
            "Vstup prekrocil maximalnu povolenu dlzku."
        )

    return obsah


def over_identifikator(hodnota: str, nazov: str) -> str:
    if not isinstance(hodnota, str) or not hodnota.strip():
        raise NeplatnyVstup(
            f"Neplatny identifikator: {nazov}."
        )

    return hodnota.strip()


def over_typ_vstupu(hodnota: str) -> str:
    """Overi, či hodnota je platný typ vstupu podľa protokolu."""
    platne = {t.value for t in TypVstupu}
    if hodnota not in platne:
        raise NeplatnyVstup(
            f"Nepodporovany typ vstupu: {hodnota}."
        )
    return hodnota


def over_media_metadata(
    media: MediaMetadata,
    typ_vstupu: str,
) -> MediaMetadata:
    """
    Overi metadáta mediálnej prílohy.

    Kontroluje:
    - identifikátor média,
    - MIME typ,
    - veľkosť,
    - referenciu na dáta,
    - konzistenciu s typom vstupu.
    """
    over_identifikator(media.identifikator_media, "identifikator_media")
    over_identifikator(media.referencia, "referencia_media")

    if not isinstance(media.mime_typ, str) or not media.mime_typ.strip():
        raise NeplatnyVstup(
            "MIME typ media musi byt neprazdny retazec."
        )

    if not isinstance(media.velkost, int) or media.velkost <= 0:
        raise NeplatnyVstup(
            "Velkost media musi byt kladne cele cislo."
        )

    if typ_vstupu == TypVstupu.AUDIO.value:
        if media.mime_typ not in POVOLENE_AUDIO_MIME:
            raise NeplatnyVstup(
                f"Nepovoleny MIME typ pre audio: {media.mime_typ}."
            )
        if media.velkost > MAXIMALNA_VELKOST_AUDIA:
            raise NeplatnyVstup(
                "Audio prekrocilo maximalnu povolenu velkost."
            )

    elif typ_vstupu == TypVstupu.IMAGE.value:
        if media.mime_typ not in POVOLENE_OBRAZ_MIME:
            raise NeplatnyVstup(
                f"Nepovoleny MIME typ pre obraz: {media.mime_typ}."
            )
        if media.velkost > MAXIMALNA_VELKOST_OBRAZKA:
            raise NeplatnyVstup(
                "Obrazok prekrocil maximalnu povolenu velkost."
            )

    else:
        raise NeplatnyVstup(
            f"Typ vstupu {typ_vstupu} nepodporuje media prilohy."
        )

    return media
