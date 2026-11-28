"""Bezpečnostná brána pre akcie systému ELA-AV0.1."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Rozhodnutie:
    povolene: bool
    dovod: str


def rozhodni_o_akcii(
    typ_akcie: str,
    *,
    externe_modely: bool = False,
    hardverove_akcie: bool = False,
    vyzadovat_schvalenie_akcie: bool = True,
    schvalene: bool = False,
    rezim_len_na_citanie: bool = True,
) -> Rozhodnutie:
    """
    Predvolene odmieta neznáme akcie.

    Podporované kategórie:
      - citanie
      - zapis
      - hardver
      - externy_model

    Táto funkcia iba rozhoduje. Sama nevykonáva žiadnu akciu.
    """
    if typ_akcie == "citanie":
        return Rozhodnutie(True, "Čítanie povolené.")

    podporovane = {"zapis", "hardver", "externy_model"}
    if typ_akcie not in podporovane:
        return Rozhodnutie(False, "Neznámy alebo nepodporovaný typ akcie.")

    if rezim_len_na_citanie:
        return Rozhodnutie(False, "Aktívny režim iba na čítanie.")

    if typ_akcie == "hardver" and not hardverove_akcie:
        return Rozhodnutie(False, "Hardvérové akcie sú vypnuté.")

    if typ_akcie == "externy_model" and not externe_modely:
        return Rozhodnutie(False, "Externé modely sú vypnuté.")

    if vyzadovat_schvalenie_akcie and not schvalene:
        return Rozhodnutie(False, "Vyžaduje sa výslovné schválenie.")

    return Rozhodnutie(True, "Akcia prešla kontrolou politiky.")
