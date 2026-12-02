from __future__ import annotations

from typing import Any

from .chyby import ChybaRozhrania

from .klient_komunikacie import (
    KlientKomunikacie,
    PrenosovaFunkcia,
)
from .model_sprav import MediaMetadata, OdpovedEla, ZiadostPouzivatela, VERZIA_PROTOKOLU
from .spracovanie_odpovedi import SpracovatelOdpovedi
from .sprava_relacii import SpravcaRelacie
from .tvorba_ziadosti import TvorcaZiadosti
from .formatovanie_vystupu import FormatovacVystupu


class RiadiacaSluzbaRozhrania:
    def __init__(
        self,
        identifikator_relacie: str | None = None,
        prenos: PrenosovaFunkcia | None = None,
        system: Any = None,
    ) -> None:
        self.relacia = SpravcaRelacie(identifikator_relacie)
        self.tvorca = TvorcaZiadosti()
        self.spracovatel = SpracovatelOdpovedi()
        self.formatovac = FormatovacVystupu()
        self.klient = KlientKomunikacie(prenos)
        self.system = system

    def prijmi_text(self, obsah: str) -> ZiadostPouzivatela:
        self.relacia.over_aktivitu()

        ziadost = self.tvorca.vytvor_textovu_ziadost(
            self.relacia.identifikator,
            obsah,
        )

        self.relacia.zaznamenaj_ziadost(ziadost)
        return ziadost

    def prijmi_audio(
        self,
        popis: str,
        media: MediaMetadata,
    ) -> ZiadostPouzivatela:
        self.relacia.over_aktivitu()

        ziadost = self.tvorca.vytvor_audio_ziadost(
            self.relacia.identifikator,
            popis,
            media,
        )

        self.relacia.zaznamenaj_ziadost(ziadost)
        return ziadost

    def prijmi_obraz(
        self,
        popis: str,
        media: MediaMetadata,
    ) -> ZiadostPouzivatela:
        self.relacia.over_aktivitu()

        ziadost = self.tvorca.vytvor_obrazovu_ziadost(
            self.relacia.identifikator,
            popis,
            media,
        )

        self.relacia.zaznamenaj_ziadost(ziadost)
        return ziadost

    def odosli_poslednu_ziadost(self, schvalene: bool = False) -> OdpovedEla:
        ziadost = self.relacia.posledna_ziadost

        if ziadost is None:
            raise ChybaRozhrania(
                "Nie je pripravena ziadost na odoslanie."
            )

        # Integrovaný režim: plný systém ELA (vnímanie->kognícia->pamäť->plán->bezpečnosť->executor->pamäť->odpoveď)
        if self.system is not None:
            try:
                vys = self.system.spracuj_pozadavku(
                    ziadost.obsah,
                    identifikator_relacie=ziadost.identifikator_relacie,
                    typ_vstupu=ziadost.typ_vstupu,
                    metadata={"media": ziadost.media.ako_slovnik() if getattr(ziadost, "media", None) else None},
                    schvalene=schvalene,
                )
                sprava = {
                    "identifikator_ziadosti": ziadost.identifikator,
                    "verzia_protokolu": VERZIA_PROTOKOLU,
                    "obsah": getattr(vys, "odpoved", ""),
                    "uspesna": bool(getattr(vys, "uspesna", False)),
                    "kod_chyby": getattr(vys, "kod_chyby", None),
                    "media": None,
                }
            except Exception as e:
                sprava = {
                    "identifikator_ziadosti": ziadost.identifikator,
                    "verzia_protokolu": VERZIA_PROTOKOLU,
                    "obsah": f"Chyba systému: {e}",
                    "uspesna": False,
                    "kod_chyby": "CHYBA_SYSTEMU",
                    "media": None,
                }

            # Aplikujeme AIChat prezentáciu z metadat, ak je k dispozícii
            try:
                ai_vystup = getattr(vys, "metadata", {}).get("ai_vystup") if "vys" in dir() else None
                if ai_vystup is not None and ai_vystup.strip():
                    sprava["obsah"] = ai_vystup
            except Exception:
                pass

            return self.spracuj_odpoved(sprava)

        sprava = self.klient.odosli(ziadost)
        return self.spracuj_odpoved(sprava)

    def spracuj_odpoved(
        self,
        sprava: str | dict[str, Any],
    ) -> OdpovedEla:
        ziadost = self.relacia.posledna_ziadost

        if ziadost is None:
            raise ChybaRozhrania(
                "Nie je vytvorena poziadavka."
            )

        odpoved = self.spracovatel.spracuj(
            sprava,
            ziadost.identifikator,
        )

        self.relacia.zaznamenaj_odpoved(odpoved)
        return odpoved

    def zobraz_odpoved(self) -> str | None:
        odpoved = self.relacia.posledna_odpoved

        if odpoved is None:
            return None

        return self.formatovac.zobrazitelny_text(odpoved)

    def ukonci_relaciu(self) -> None:
        self.relacia.ukonci()
