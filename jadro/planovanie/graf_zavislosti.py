"""Deterministické plánovanie úloh podľa ich závislostí."""

from collections.abc import Mapping, Sequence


def usporiadaj_fazy(
    zavislosti: Mapping[str, Sequence[str]],
) -> list[str]:
    """
    Vráti stabilné topologické poradie.

    Kľúč predstavuje fázu, hodnota obsahuje fázy, ktoré musia
    byť dokončené pred jej spustením.
    Neznáme závislosti a cykly sa odmietnu.
    """
    uzly = list(zavislosti)

    if len(uzly) != len(set(uzly)):
        raise ValueError("Duplicitné fázy.")

    znamy_set = set(uzly)

    for faza, predchodcovia in zavislosti.items():
        if not isinstance(faza, str) or not faza.strip():
            raise ValueError("Názov fázy musí byť neprázdny reťazec.")
        if isinstance(predchodcovia, (str, bytes)):
            raise ValueError(
                f"Závislosti fázy {faza!r} musia byť zoznamom."
            )
        if len(predchodcovia) != len(set(predchodcovia)):
            raise ValueError(
                f"Fáza {faza!r} obsahuje duplicitné závislosti."
            )
        for predchodca in predchodcovia:
            if predchodca not in znamy_set:
                raise ValueError(
                    f"Neznáma závislosť {predchodca!r} vo fáze {faza!r}."
                )
            if predchodca == faza:
                raise ValueError(
                    f"Fáza {faza!r} závisí sama od seba."
                )

    zostavajuce = {
        faza: list(predchodcovia)
        for faza, predchodcovia in zavislosti.items()
    }
    vysledok = []

    while zostavajuce:
        pripravene = [
            faza
            for faza in uzly
            if faza in zostavajuce and not zostavajuce[faza]
        ]

        if not pripravene:
            cykly = ", ".join(zostavajuce)
            raise ValueError(
                f"Zistený cyklus v závislostiach: {cykly}"
            )

        for faza in pripravene:
            vysledok.append(faza)
            del zostavajuce[faza]

        hotove = set(vysledok)
        for predchodcovia in zostavajuce.values():
            predchodcovia[:] = [
                p for p in predchodcovia if p not in hotove
            ]

    return vysledok
