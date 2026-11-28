"""
Rozhranie pre rozpoznávanie reči (STT - Speech To Text).

Tento modul definuje abstraktné rozhranie, ktoré musí implementovať
konkrétny backend pre rozpoznávanie reči. Samotný backend nie je
v tomto module implementovaný.

Stavy adaptéra:
    - PRIPRAVENY: rozhranie existuje, backend nie je pripojený
    - PRIPOJENY: backend je pripojený a pripravený
    - NEPODPOROVANY: backend nie je dostupný v tomto prostredí

Dôležité: existencia tohto rozhrania nie je dôkazom, že ELA
dokáže rozpoznávať reč. Na to je potrebný pripojený a otestovaný
backend.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from enum import Enum

from pouzivatelske_rozhranie.model_sprav import MediaMetadata


class StavAdaptera(str, Enum):
    PRIPRAVENY = "pripraveny"
    PRIPOJENY = "pripojeny"
    NEPODPOROVANY = "nepodporovany"


class BackendRozpoznávaniaReči(ABC):
    """
    Abstraktné rozhranie pre backend rozpoznávania reči.

    Konkrétna implementácia môže použiť lokálny model, knižnicu
    alebo externú službu. Toto rozhranie zaisťuje, že výmena
    backendu nezasahuje do zvyšku systému.
    """

    @abstractmethod
    def je_dostupny(self) -> bool:
        """Vráti True, ak je backend pripojený a funkčný."""
        ...

    @abstractmethod
    def rozpoznaj(self, media: MediaMetadata) -> str:
        """
        Prevedie zvukové dáta na text.

        Parametre:
            media: metadáta a referencia na zvukové dáta

        Návrat:
            rozpoznaný text

        Môže vyhodiť výnimku, ak rozpoznávanie zlyhá alebo
        ak backend nie je pripojený.
        """
        ...


class AdapterRozpoznávaniaReči:
    """
    Adaptér, ktorý spája vstupné zvukové dáta s backendom
    rozpoznávania reči.

    Pôvodne je v stave PRIPRAVENY. Po pripojení backendu
    prejde do stavu PRIPOJENY. Ak backend nie je v prostredí
    dostupný, prejde do NEPODPOROVANY.
    """

    def __init__(self) -> None:
        self._backend: BackendRozpoznávaniaReči | None = None
        self.stav = StavAdaptera.PRIPRAVENY

    def pripoj_backend(
        self,
        backend: BackendRozpoznávaniaReči,
    ) -> None:
        if not isinstance(backend, BackendRozpoznávaniaReči):
            raise TypeError(
                "Backend musi byt instancia BackendRozpoznavaniaReci."
            )
        self._backend = backend
        self.stav = StavAdaptera.PRIPOJENY

    def odpoj_backend(self) -> None:
        self._backend = None
        self.stav = StavAdaptera.PRIPRAVENY

    @property
    def je_pripojeny(self) -> bool:
        return self._backend is not None

    def rozpoznaj(self, media: MediaMetadata) -> str:
        if self._backend is None:
            raise RuntimeError(
                "Backend rozpoznavania reci nie je pripojeny."
            )
        if not self._backend.je_dostupny():
            raise RuntimeError(
                "Backend rozpoznavania reci nie je dostupny."
            )
        return self._backend.rozpoznaj(media)