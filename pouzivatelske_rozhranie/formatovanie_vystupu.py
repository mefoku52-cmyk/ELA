from __future__ import annotations

from .model_sprav import OdpovedEla


class FormatovacVystupu:
    @staticmethod
    def zobrazitelny_text(odpoved: OdpovedEla) -> str:
        return odpoved.obsah

    @staticmethod
    def ako_slovnik(odpoved: OdpovedEla) -> dict:
        vysledok = {
            "obsah": odpoved.obsah,
            "uspesna": odpoved.uspesna,
            "kod_chyby": odpoved.kod_chyby,
            "identifikator_ziadosti": odpoved.identifikator_ziadosti,
            "cas_vytvorenia": odpoved.cas_vytvorenia,
        }

        if odpoved.media is not None:
            vysledok["media"] = odpoved.media.ako_slovnik()

        return vysledok
