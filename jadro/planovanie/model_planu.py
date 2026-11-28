"""Datový model a validácia plánov ELA-AV0.1."""

from dataclasses import dataclass
from typing import Tuple


@dataclass(frozen=True)
class Krok:
    """Jeden navrhovaný krok bez možnosti jeho vykonania."""

    identifikator: str
    popis: str
    zavislosti: Tuple[str, ...] = ()


@dataclass(frozen=True)
class Plan:
    """Opis cieľa a krokov navrhovaného plánu."""

    ciel: str
    kroky: Tuple[Krok, ...]


@dataclass(frozen=True)
class VysledokValidacie:
    """Výsledok kontroly plánu."""

    platny: bool
    chyby: Tuple[str, ...]


def validuj_plan(plan: Plan) -> VysledokValidacie:
    """Skontroluje plán bez vykonania akejkoľvek akcie."""

    chyby = []

    if not isinstance(plan, Plan):
        return VysledokValidacie(
            False, ("Vstup nie je objekt typu Plan.",)
        )

    if not isinstance(plan.ciel, str) or not plan.ciel.strip():
        chyby.append("Cieľ plánu nesmie byť prázdny.")

    if not isinstance(plan.kroky, tuple) or not plan.kroky:
        chyby.append("Plán musí obsahovať aspoň jeden krok.")
        return VysledokValidacie(False, tuple(chyby))

    identifikatory = []
    for index, krok in enumerate(plan.kroky):
        if not isinstance(krok, Krok):
            chyby.append(f"Krok na pozícii {index} nemá správny typ.")
            continue

        if not isinstance(krok.identifikator, str) or not krok.identifikator.strip():
            chyby.append(f"Krok na pozícii {index} nemá identifikátor.")
        else:
            identifikatory.append(krok.identifikator)

        if not isinstance(krok.popis, str) or not krok.popis.strip():
            chyby.append(
                f"Krok '{krok.identifikator}' nemá platný popis."
            )

        if not isinstance(krok.zavislosti, tuple):
            chyby.append(
                f"Závislosti kroku '{krok.identifikator}' musia byť n-tica."
            )

    if len(identifikatory) != len(set(identifikatory)):
        chyby.append("Identifikátory krokov sa musia navzájom líšiť.")

    dostupne = set(identifikatory)

    for krok in plan.kroky:
        if not isinstance(krok, Krok):
            continue
        if not isinstance(krok.zavislosti, tuple):
            continue

        for zavislost in krok.zavislosti:
            if zavislost not in dostupne:
                chyby.append(
                    f"Krok '{krok.identifikator}' odkazuje na "
                    f"neexistujúcu závislosť '{zavislost}'."
                )
            if zavislost == krok.identifikator:
                chyby.append(
                    f"Krok '{krok.identifikator}' závisí sám od seba."
                )

    # Kontrola cyklov v závislostiach.
    platne_kroky = {
        krok.identifikator: krok
        for krok in plan.kroky
        if isinstance(krok, Krok)
        and isinstance(krok.identifikator, str)
        and krok.identifikator.strip()
    }

    stav = {}

    def navstiv(identifikator):
        stav[identifikator] = 1

        for zavislost in platne_kroky[identifikator].zavislosti:
            if zavislost not in platne_kroky:
                continue

            if stav.get(zavislost) == 1:
                return True

            if stav.get(zavislost, 0) == 0 and navstiv(zavislost):
                return True

        stav[identifikator] = 2
        return False

    for identifikator in platne_kroky:
        if stav.get(identifikator, 0) == 0:
            if navstiv(identifikator):
                chyby.append("Plán obsahuje cyklus v závislostiach.")
                break

    return VysledokValidacie(not chyby, tuple(chyby))
