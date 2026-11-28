"""
Rozhranie pre syntézu reči (TTS - Text To Speech).

Tento modul definuje abstraktné rozhranie, ktoré musí implementovať
konkrétny backend pre syntézu reči. Samotný backend nie je
v tomto module implementovaný.

Stavy adaptéra:
    - PRIPRAVENY: rozhranie existuje, backend nie je pripojený
    - PRIPOJENY: backend je pripojený a pripravený
    - NEPODPOROVANY: backend nie je dostupný v tomto prostredí

Dôležité: existencia tohto rozhrania nie je dôkazom, že ELA
dokáže hovoriť. Na to je potrebný pripojený a otestovaný backend.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from enum import Enum

from pouzivatelske_rozhranie.model_sprav import MediaMetadata


class StavSyntezy(str, Enum):
    PRIPRAVENY = "pripraveny"
    PRIPOJENY = "pripojeny"
    NEPODPOROVANY = "nepodporovany"


class BackendSyntezyReči(ABC):
    """
    Abstraktné rozhranie pre backend syntézy reči.

    Konkrétna implementácia môže použiť lokálny model, knižnicu
    alebo externú službu. Toto rozhranie zaisťuje, že výmena
    backendu nezasahuje do zvyšku systému.
    """

    @abstractmethod
    def je_dostupny(self) -> bool:
        """Vráti True, ak je backend pripojený a funkčný."""
        ...

    @abstractmethod
    def syntetizuj(self, text: str) -> MediaMetadata:
        """
        Prevedie text na reč.

        Parametre:
            text: text, ktorý sa má previesť na hlas

        Návrat:
            metadáta a referencia na vygenerované zvukové dáta

        Môže vyhodiť výnimku, ak syntéza zlyhá alebo ak backend
        nie je pripojený.
        """
        ...


class AdapterSyntezyReči:
    """
    Adaptér, ktorý spája textový výstup s backendom
    syntézy reči.

    Pôvodne je v stave PRIPRAVENY. Po pripojení backendu
    prejde do stavu PRIPOJENY.
    """

    def __init__(self) -> None:
        self._backend: BackendSyntezyReči | None = None
        self.stav = StavSyntezy.PRIPRAVENY

    def pripoj_backend(
        self,
        backend: BackendSyntezyReči,
    ) -> None:
        if not isinstance(backend, BackendSyntezyReči):
            raise TypeError(
                "Backend musi byt instancia BackendSyntezyReci."
            )
        self._backend = backend
        self.stav = StavSyntezy.PRIPOJENY

    def odpoj_backend(self) -> None:
        self._backend = None
        self.stav = StavSyntezy.PRIPRAVENY

    @property
    def je_pripojeny(self) -> bool:
        return self._backend is not None

    def syntetizuj(self, text: str) -> MediaMetadata:
        if self._backend is None:
            raise RuntimeError(
                "Backend syntezy reci nie je pripojeny."
            )
        if not self._backend.je_dostupny():
            raise RuntimeError(
                "Backend syntezy reci nie je dostupny."
            )
        return self._backend.syntetizuj(text)