"""
Špecifikácia hranice medzi P0 klientom a budúcou P1 komunikačnou bránou.

Tento modul definuje:
- formát požiadaviek a odpovedí pre Android klienta,
- správanie pri strate spojenia,
- identifikáciu relácií,
- prácu s mediálnymi prílohami,
- chybové stavy a kódy,
- bezpečnostné pravidlá klienta,
- kontrolu kompatibility klienta s protokolom.

P1 sa tu neimplementuje. Pripravuje sa iba čistá hranica,
na ktorú sa P1 neskôr napojí.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from pouzivatelske_rozhranie.model_sprav import VERZIA_PROTOKOLU


class KodChybyKlienta(str, Enum):
    """Kódy chýb, ktoré môže klient prijať alebo odoslať."""
    NEPLATNY_VSTUP = "NEPLATNY_VSTUP"
    NEPLATNA_ODPOVED = "NEPLATNA_ODPOVED"
    NESULAD_IDENTIFIKATOROV = "NESULAD_IDENTIFIKATOROV"
    NEPODOROVANA_VERZIA = "NEPODOROVANA_VERZIA"
    RELACIA_UKONCENA = "RELACIA_UKONCENA"
    KOMUNIKACIA_NEDOSTUPNA = "KOMUNIKACIA_NEDOSTUPNA"
    PREKROCENY_CASOVY_LIMIT = "PREKROCENY_CASOVY_LIMIT"
    ODPOJENIE_SPOJENIA = "ODPOJENIE_SPOJENIA"
    NEPLATNE_MEDIA = "NEPLATNE_MEDIA"
    NEZNAMA_CHYBA = "NEZNAMA_CHYBA"


class StavSpojenia(str, Enum):
    ODPOJENE = "odpojene"
    PRIPOJUJE = "pripojuje"
    PRIPOJENE = "pripojene"
    ODPOJUJE = "odpojuje"
    CHYBA_SPOJENIA = "chyba_spojenia"


@dataclass(frozen=True, slots=True)
class SpecifikaciaKlienta:
    """
    Špecifikácia požiadaviek na Android klienta.

    Definuje, čo musí Android aplikácia podporovať, aby
    bola kompatibilná s protokolom P0.
    """
    podporovana_verzia_protokolu: str = VERZIA_PROTOKOLU
    podporovane_typy_vstupu: tuple[str, ...] = ("text", "audio", "image")
    vyzaduje_identifikaciu_relacie: bool = True
    vyzaduje_verziu_protokolu: bool = True
    vyaduje_schvalovanie_akcii: bool = True
    externe_modely_povolene: bool = False
    hardverove_akcie_povolene: bool = False

    def je_kompatibilna_verzia(self, verzia: str) -> bool:
        return verzia == self.podporovana_verzia_protokolu

    def je_podporovany_typ(self, typ: str) -> bool:
        return typ in self.podporovane_typy_vstupu


class SpravcaSpojenia:
    """
    Spravuje stav spojenia medzi P0 klientom a budúcou P1.

    Sleduje prechod medzi stavmi spojenia a poskytuje
    informáciu o aktuálnom stave. Neprijíma samotné sieťové
    spojenie – to zaisťuje až P1.
    """

    def __init__(self) -> None:
        self._stav = StavSpojenia.ODPOJENE
        self._specifikacia = SpecifikaciaKlienta()

    @property
    def stav(self) -> StavSpojenia:
        return self._stav

    @property
    def specifikacia(self) -> SpecifikaciaKlienta:
        return self._specifikacia

    def zacni_pripojanie(self) -> None:
        if self._stav != StavSpojenia.ODPOJENE:
            raise RuntimeError(
                f"Nemozno pripojit: stav je {self._stav.value}."
            )
        self._stav = StavSpojenia.PRIPOJUJE

    def potvrd_pripojenie(self) -> None:
        if self._stav != StavSpojenia.PRIPOJUJE:
            raise RuntimeError(
                f"Nemozno potvrdit pripojenie: stav je {self._stav.value}."
            )
        self._stav = StavSpojenia.PRIPOJENE

    def zacni_odpojenie(self) -> None:
        if self._stav not in (
            StavSpojenia.PRIPOJENE,
            StavSpojenia.CHYBA_SPOJENIA,
        ):
            raise RuntimeError(
                f"Nemozno odpojit: stav je {self._stav.value}."
            )
        self._stav = StavSpojenia.ODPOJUJE

    def potvrd_odpojenie(self) -> None:
        if self._stav != StavSpojenia.ODPOJUJE:
            raise RuntimeError(
                f"Nemozno potvrdit odpojenie: stav je {self._stav.value}."
            )
        self._stav = StavSpojenia.ODPOJENE

    def nahlas_chybu_spojenia(self) -> None:
        self._stav = StavSpojenia.CHYBA_SPOJENIA

    @property
    def je_pripojene(self) -> bool:
        return self._stav == StavSpojenia.PRIPOJENE

    def over_kompatibilitu_klienta(
        self,
        verzia_protokolu: str,
        podporovane_typy: list[str],
    ) -> bool:
        """
        Overí, či je klient kompatibilný s protokolom P0.
        """
        if not self._specifikacia.je_kompatibilna_verzia(
            verzia_protokolu
        ):
            return False

        for typ in podporovane_typy:
            if not self._specifikacia.je_podporovany_typ(typ):
                return False

        return True