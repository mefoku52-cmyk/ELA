from __future__ import annotations

from typing import Any

from .chyby import (
    ChybaRozhrania,
    NeplatnyVstup,
    NeplatnaOdpoved,
    NesuladIdentifikatorov,
    NepodporovanaVerziaProtokolu,
    RelaciaUkoncena,
    KomunikaciaNedostupna,
)
from .klient_komunikacie import PrenosovaFunkcia
from .model_sprav import (
    ZiadostPouzivatela,
    OdpovedEla,
    MediaMetadata,
    StavRozhrania,
    TypVstupu,
    VERZIA_PROTOKOLU,
)
from .riadiaca_sluzba import RiadiacaSluzbaRozhrania


class RozhraniePouzivatela:
    """
    Verejny vstupny bod P0.

    Zachovava jednoduche rozhranie pre pouzivatelskeho klienta
    a deleguje jednotlive ulohy na samostatne moduly.
    """

    def __init__(
        self,
        identifikator_relacie: str | None = None,
        prenos: PrenosovaFunkcia | None = None,
    ) -> None:
        self.sluzba = RiadiacaSluzbaRozhrania(
            identifikator_relacie=identifikator_relacie,
            prenos=prenos,
        )

    @property
    def identifikator_relacie(self) -> str:
        return self.sluzba.relacia.identifikator

    @property
    def stav(self) -> StavRozhrania:
        return self.sluzba.relacia.stav

    @property
    def posledna_ziadost(self) -> ZiadostPouzivatela | None:
        return self.sluzba.relacia.posledna_ziadost

    @property
    def posledna_odpoved(self) -> OdpovedEla | None:
        return self.sluzba.relacia.posledna_odpoved

    def prijmi_text(self, obsah: str) -> ZiadostPouzivatela:
        return self.sluzba.prijmi_text(obsah)

    def prijmi_audio(
        self,
        popis: str,
        media: MediaMetadata,
    ) -> ZiadostPouzivatela:
        return self.sluzba.prijmi_audio(popis, media)

    def prijmi_obraz(
        self,
        popis: str,
        media: MediaMetadata,
    ) -> ZiadostPouzivatela:
        return self.sluzba.prijmi_obraz(popis, media)

    def spracuj_odpoved(
        self,
        sprava: str | dict[str, Any],
    ) -> OdpovedEla:
        return self.sluzba.spracuj_odpoved(sprava)

    def odosli_poslednu_ziadost(self) -> OdpovedEla:
        return self.sluzba.odosli_poslednu_ziadost()

    def zobraz_odpoved(self) -> str | None:
        return self.sluzba.zobraz_odpoved()

    def pripoj_komunikaciu(self, prenos: PrenosovaFunkcia) -> None:
        self.sluzba.klient.pripoj(prenos)

    def odpoj_komunikaciu(self) -> None:
        self.sluzba.klient.odpoj()

    def ziskaj_stav(self) -> dict[str, str | None]:
        return self.sluzba.relacia.stav_relacie()

    def ukonci_relaciu(self) -> None:
        self.sluzba.ukonci_relaciu()


def vytvor_rozhranie(
    identifikator_relacie: str | None = None,
    prenos: PrenosovaFunkcia | None = None,
) -> RozhraniePouzivatela:
    return RozhraniePouzivatela(
        identifikator_relacie=identifikator_relacie,
        prenos=prenos,
    )


__all__ = [
    "ChybaRozhrania",
    "NeplatnyVstup",
    "NeplatnaOdpoved",
    "NesuladIdentifikatorov",
    "NepodporovanaVerziaProtokolu",
    "RelaciaUkoncena",
    "KomunikaciaNedostupna",
    "ZiadostPouzivatela",
    "OdpovedEla",
    "MediaMetadata",
    "StavRozhrania",
    "TypVstupu",
    "VERZIA_PROTOKOLU",
    "RozhraniePouzivatela",
    "vytvor_rozhranie",
]
