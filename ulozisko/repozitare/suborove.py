from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from jadro.spolocne.kontrakty import novy_id, teraz_iso
from jadro.spolocne.udalosti import SystemovaUdalost, SberacUdalosti
from pamat.rozhranie.modely import ZaznamPamate, TypPamate


class ChybaUloziskaPamate(Exception):
    """Chyba pri ukladaní do dlhodobej pamäte."""
    pass


class SuboroveUlozisko:
    """Wrapper pre interný úložisko dat so supportom pro atomické úpravy."""

    def __init__(self, data: dict[str, dict[str, Any]]) -> None:
        self._data = data

    def uloz(self, z: Any) -> None:
        if isinstance(z, ZaznamPamate):
            ident = z.identifikator
            self._data[ident] = z.ako_slovnik()
        else:
            ident = z.get("identifikator", novy_id("lm"))
            self._data[ident] = z

    def upgrad_atomicky(self, funkcia: callable) -> None:
        """Atomicky Upraví data - zavolá funkciu s datami a uloží výsledok."""
        try:
            funkcia(self._data)
        finally:
            self._uloz()

    def _uloz(self) -> None:
        with open(self.cesta, "w", encoding="utf-8") as f:
            json.dump(self._data, f, ensure_ascii=False, indent=2)


class VyhladajVysledok:
    """Výsledok vyhľadávania v dlhodobej pamäti."""

    def __init__(self, zaznamy: list[dict[str, Any]] = None):
        self.zaznamy = zaznamy or []


class DlhodobaPamatRepo:
    """Dlhodobá pamäťová repozitár na ukladanie epizód na disk.

    Ukladá údaje do suborového systému pod daným cestou.
    Kompatibilný so štruktúrou SberacUdalosti.
    """

    def __init__(self, cesta: Union[str, Path]) -> None:
        self.cesta = Path(cesta)
        self.cesta.parent.mkdir(parents=True, exist_ok=True)
        self._data: dict[str, dict[str, Any]] = {}
        self._nacitaj()

    def _nacitaj(self) -> None:
        """Načíta existujúce dáta zo súboru, akexistuje."""
        if self.cesta.is_file():
            try:
                with open(self.cesta, "r", encoding="utf-8") as f:
                    self._data = json.load(f)
            except (json.JSONDecodeError, IOError):
                self._data = {}
        else:
            self._data = {}

    @property
    def _ulozisko(self) -> SuboroveUlozisko:
        """Interní úložisko dat (pro kompatibilitu s testami)."""
        return SuboroveUlozisko(self._data)

    @_ulozisko.setter
    def _ulozisko(self, value: SuboroveUlozisko) -> None:
        self._data = value._data if hasattr(value, '_data') else value

    def nacitaj(self, identifikator: str) -> Any:
        """Načíta uložený záznam podľa identifikátora.
        
        Args:
            identifikátor: Identifikátor na vyhľadanie.
        
        Returns:
            Uložený záznam vo forme ZaznamPamate dict alebo SystemovaUdalost,
            podľa formátu uložených dát. Ak nenájde, vraci None.
        """
        # Search for the record with matching identifikator in stored data
        for stored_id, data in self._data.items():
            if stored_id == identifikator or data.get("identifikator") == identifikator:
                # Zisti formát podľa prítomnosti klúčových polí
                if "obsah" in data:
                    # Formát ZaznamPamate (episodická / semantická pamäť)
                    return ZaznamPamate(
                        identifikator=data["identifikator"],
                        typ=data["typ"],
                        obsah=data["obsah"],
                        metadata=data.get("metadata", {}),
                        povod=data.get("povod", "neznamy"),
                        doveryhodnost=float(data.get("doveryhodnost", 0.5)),
                        korelacny_identifikator=data.get("korelacny_identifikator"),
                    )
                elif "detail" in data:
                    # Formát SystemovaUdalost (události)
                    from jadro.spolocne.udalosti import SystemovaUdalost
                    return SystemovaUdalost(
                        identifikator=data["identifikator"],
                        typ=data["typ"],
                        zdroj=data["zdroj"],
                        korelacny_identifikator=data.get("korelacny_identifikator"),
                        cas=data.get("cas", ""),
                        detail=data.get("detail", {}),
                    )
                else:
                    # Neznámny formát - vraci hrraw dict so supportom pre identifikator
                    return data
        
        # Also check if identifikator is a direct key (backward compatibility)
        if identifikator in self._data:
            data = self._data[identifikator]
            if "obsah" in data:
                return ZaznamPamate(
                    identifikator=data["identifikator"],
                    typ=data["typ"],
                    obsah=data["obsah"],
                    metadata=data.get("metadata", {}),
                    povod=data.get("povod", "neznamy"),
                    doveryhodnost=float(data.get("doveryhodnost", 0.5)),
                    korelacny_identifikator=data.get("korelacny_identifikator"),
                )
            elif "detail" in data:
                from jadro.spolocne.udalosti import SystemovaUdalost
                return SystemovaUdalost(
                    identifikator=data["identifikator"],
                    typ=data["typ"],
                    zdroj=data["zdroj"],
                    korelacny_identifikator=data.get("korelacny_identifikator"),
                    cas=data.get("cas", ""),
                    detail=data.get("detail", {}),
                )
        
        return None

    def _uloz(self) -> None:
        """Ulož aktuálna data do súboru."""
        with open(self.cesta, "w", encoding="utf-8") as f:
            json.dump(self._data, f, ensure_ascii=False, indent=2)

    def uloz(self, z: Any) -> None:
        """Explicitná metóda na uloženie dat do súboru."""
        if isinstance(z, ZaznamPamate):
            ident = z.identifikator
            self._data[ident] = z.ako_slovnik()
        else:
            ident = z.get("identifikator", novy_id("lm"))
            self._data[ident] = z
        self._uloz()

    def zapis(self, udalost: SystemovaUdalost) -> SystemovaUdalost:
        """Zapíše udalost do repozitára.
        
        Args:
            udalost: SystemovaUdalost na uloženie.
        
        Returns:
            Uložená udalost so vygenerovaným identifikátorom.
        """
        identifikator = udalost.identifikator
        data: dict[str, Any] = {
            "identifikator": udalost.identifikator,
            "typ": udalost.typ,
            "zdroj": udalost.zdroj,
            "korelacny_identifikator": udalost.korelacny_identifikator,
            "cas": udalost.cas,
            "detail": udalost.detail,
        }
        self._data[identifikator] = data
        self._uloz()
        return udalost

    def vyhladaj(self, dotaz: str, limit: int = 5, typ: str | None = None) -> VyhladajVysledok:
        """Vyhľadá udalosti podľa obsahu dotazu.
        
        Args:
            dotaz: Počiatočný údaj na základe ktorého sa vyhľadáva.
            limit: Maximálny počet výsledkov.
            typ: Typúdaj na vyhľadanie (voliteľné).
        
        Returns:
            VyhladajVysledok so zoznamom zaznamy.
        """
        zaznamy: list[dict[str, Any]] = []
        dotaz_lower = dotaz.lower().strip()
        
        for data in self._data.values():
            # Simple search in detail fields and typ
            detail_str = str(data.get("detail", "")).lower()
            typ_str = data.get("typ", "").lower()
            matches_typ = typ is None or typ_str == typ.lower()
            if dotaz_lower in detail_str and matches_typ:
                zaznamy.append(data)
                if len(zaznamy) >= limit:
                    break
        
        return VyhladajVysledok(zaznamy)

    def vyhladaj_podle_identifikatora(self, identifikator: str) -> Optional[SystemovaUdalost]:
        """Načíta udalost podľa identifikátora.
        
        Args:
            identifikátor: Identifikátor na vyhľadanie.
        
        Returns:
            SystemovaUdalost ak nájde, inak None.
        """
        data = self._data.get(identifikator)
        if data is None:
            return None
        from jadro.spolocne.udalosti import SystemovaUdalost
        return SystemovaUdalost(
            identifikator=data["identifikator"],
            typ=data["typ"],
            zdroj=data["zdroj"],
            korelacny_identifikator=data.get("korelacny_identifikator"),
            cas=data.get("cas", ""),
            detail=data.get("detail", {}),
        )

    def vyhladaj_vsetky(self) -> list[SystemovaUdalost]:
        """Vráti všetky uložené udalosti.
        
        Returns:
            Zoznam všetkých SystemovaUdalost.
        """
        from jadro.spolocne.udalosti import SystemovaUdalost
        result: list[SystemovaUdalost] = []
        for data in self._data.values():
            result.append(
                SystemovaUdalost(
                    identifikator=data["identifikator"],
                    typ=data["typ"],
                    zdroj=data["zdroj"],
                    korelacny_identifikátor=data.get("korelacny_identifikátor"),
                    cas=data.get("cas", ""),
                    detail=data.get("detail", {}),
                )
            )
        return result

    def vymaz(self, identifikátor: str) -> bool:
        """Odstráni udalost podľa identifikátora.
        
        Args:
            identifikátor: Identifikátor na odstránenie.
        
        Returns:
            True ak bol úspešne odstránený, inak False.
        """
        if identifikátor in self._data:
            del self._data[identifikátor]
            self._uloz()
            return True
        return False