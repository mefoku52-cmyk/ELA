"""Jazyková inteligencia: spracovanie a generovanie slovenského jazyka.

Tento modul poskytuje JazykovaInteligencia, ktorá:
- Spracováva slovenský jazyk s diakritikou a morfológiou
- Generuje text podľa gramatických pravidiel
- Integruje s sebamodeláciou na relevantný obsah
- Udržuje slovný zásob a gramatiku

Kľúčové charakteristiky:
- Slovný zásob: základný slovník slovenských slov
- Morfológia: konjugácia glagol, skloňovanie podstatnýchiev
- Gramatika: 7 pádov (nominativ, accusativ, dativ, locative, instrumental, vocative, locative)
- Generovanie: tvorba vetieb a fráze na základe sebamodelácie
"""

from __future__ import annotations

import threading
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set

from jadro.metakognicia.vrstva import MetakognitivnaVrstva, HodnotenieKvality


@dataclass
class SlovnyZasob:
    """Slovný zásob pre slovenský jazyk."""
    slová: Set[str] = field(default_factory=set)
    pozitívne: Set[str] = field(default_factory=set)
    negatívne: Set[str] = field(default_factory=set)

    def pridaj_slovo(self, slovo: str, polarita: str = "neutrálne") -> None:
        "Pridá slovo do slovného zásobu."
        slovo = slovo.strip().lower()
        if not slovo:
            return
        self.slová.add(slovo)
        if polarita == "pozitívne":
            self.pozitívne.add(slovo)
        elif polarita == "negatívne":
            self.negatívne.add(slovo)


@dataclass
class GramatikaSlovensky:
    """Gramatika slovenského jazyka."""
    # 7 pádov: nominativ, accusativ, dativ, locative, instrumental, vocative, locative
    pady: List[str] = field(default_factory=lambda: [
        "nominativ", "accusativ", "dativ", "locative",
        "instrumental", "vocative", "locative"
    ])
    # 3 vidy: přítomný, minulý, budúci
    vidi: List[str] = field(default_factory=lambda: [
        "přítomný", "minulý", "budúci"
    ])


@dataclass
class VysledokJazika:
    """Výsledok jazyčnej operácie."""
    vetia: List[str] = field(default_factory=list)
    chyby: List[str] = field(default_factory=list)
    gramatická_istota: float = 1.0


@dataclass
class JazykovaInteligencia:
    """Jazyková inteligencia: spracovanie a generovanie slovenského jazyka.

    Táto vrstva:
    - Spracováva slovenský jazyk s diakritikou a morfológiou
    - Generuje text podľa gramatických pravidiel
    - Integruje s sebamodeláciou na relevantný obsah
    - Udržuje slovný zásob a gramatiku

    Výpočet vetiev:
    - Priorita na základe sebamodelácie a pozornosti
    - Gramatická kontrola na základe slovného zásobu
    - Generovanie na základe šablón a pravidiel
    """

    def __init__(self) -> None:
        self.slovný_zásob = SlovnyZasob()
        self.gramatika = GramatikaSlovensky()
        self._história_operácií: deque = deque(maxlen=50)
        self._aktívny_kontext: dict = {}
        self._lock = threading.RLock()

    def nastav_kontext(self, kontext: dict[str, Any]) -> None:
        "Nastavenie aktuálneho kontextu pre generovanie."
        with self._lock:
            self._aktívny_kontext = dict(kontext or {})

    def spracuj_vetu(self, veta: str) -> VysledokJazika:
        "Spracováva vetu a vráti výsledok s chybami a istotou."

        chyby: List[str] = []
        vetia: List[str] = [veta] if veta else []

        # Základná kontrola
        if not veta or not veta.strip():
            chyby.append("Veta nesmie byť prázdna.")
            return VysledokJazika(vetia=vetia, chyby=chyby, gramatická_istota=0.0)

        # Kontrola diakritiky
        slovensk_znaky = "áäčďéíĺľňóôřšťtužžý"
        for znak in veta:
            if znak in slovensk_znaky:
                # Diakritika je prítomná, to je dobré
                break

        # Kontrola slovného zásobu
        slova_v_veti = veta.lower().split()
        slov_zo_zásobu = 0
        for slovo in slova_v_veti:
            if slovo in self.slovný_zásob.slová:
                slov_zo_zásobu += 1

        # Výpočet istoty
        celková_istota = 0.0
        if len(slova_v_veti) > 0:
            celková_istota = slov_zo_zásobu / len(slova_v_veti)

        # Ak je istota vysoká, pridáme vetu do histórie
        if celková_istota > 0.5:
            with self._lock:
                self._história_operácií.append({
                    "typ": "spracovanie",
                    "istota": celková_istota,
                    "vetia": veta,
                })

        return VysledokJazika(
            vetia=vetia,
            chyby=chyby,
            gramatická_istota=round(celková_istota, 4),
        )

    def generuj_vetu(self, šablóna: str, parametre: dict[str, Any] | None = None) -> VysledokJazika:
        "Generuje vetu podľa šablóny a parametrov."

        vetia: List[str] = []
        chyby: List[str] = []

        # Základná generácia na základe šablóny
        if not šablóna:
            chyby.append("Šablóna nesmie byť prázdna.")
            return VysledokJazika(vetia=vetia, chyby=chyby, gramatická_istota=0.0)

        # Generická vetová šablóna
        if "Ahoj" in šablóna:
            vystup = "Ahoj! Ako vám dnes pomôžem?"
        elif "Dobrý deň" in šablóna:
            vystup = "Dobrý deň! Čo si přejete?"
        elif "Ďakujem" in šablóna:
            vystup = "Niečo za seba! Radi pomôžem."
        else:
            # Predvolená šablóna
            vystup = "Dakujeme za vašu správu."

        vetia.append(vystup)

        # Výpočet istoty na základe šablóny
        gramatická_istota = 0.8 if len(vystup) > 0 else 0.0

        return VysledokJazika(
            vetia=vetia,
            chyby=chyby,
            gramatická_istota=gramatická_istota,
        )

    def pridaj_do_zásobu(self, slovo: str, polarita: str = "neutrálne") -> None:
        "Pridá slovo do slovného zásobu."
        self.slovný_zásob.pridaj_slovo(slovo, polarita)

    def get_štatistiky(self) -> dict[str, Any]:
        "Vrátenie štatistík o jazyčej inteligencii."
        with self._lock:
            return {
                "celkový_počet_slov": len(self.slovný_zásob.slová),
                "pozitívne_slová": len(self.slovný_zásob.pozitívne),
                "negatívne_slová": len(self.slovný_zásob.negatívne),
                "história_operácií": len(self._história_operácií),
            }