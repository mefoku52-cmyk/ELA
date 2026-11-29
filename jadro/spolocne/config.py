"""Načítanie konfigurácie systému."""
from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class BezpecnostnaKonfiguracia:
    externe_modely: bool = False
    hardverove_akcie: bool = False
    vyzadovat_schvalenie_akcie: bool = True
    rezim_len_na_citanie: bool = True


@dataclass(frozen=True)
class SukromieKonfiguracia:
    # Persistent memory is opt-in because it may contain user requests.
    dlhodoba_pamat_povolena: bool = False


@dataclass(frozen=True)
class KonfiguraciaSystemu:
    koren: Path
    bezpecnost: BezpecnostnaKonfiguracia
    sukromie: SukromieKonfiguracia = SukromieKonfiguracia()


def nacitaj_konfiguraciu(koren: Path) -> KonfiguraciaSystemu:
    cfg_path = koren / "konfiguracia" / "vychodzie_hodnoty.toml"
    data = {}
    if cfg_path.is_file():
        with cfg_path.open("rb") as f:
            data = tomllib.load(f)
    sec = data.get("bezpecnost", {})
    privacy = data.get("sukromie", {})
    return KonfiguraciaSystemu(
        koren=koren,
        bezpecnost=BezpecnostnaKonfiguracia(
            externe_modely=bool(sec.get("externe_modely", False)),
            hardverove_akcie=bool(sec.get("hardverove_akcie", False)),
            vyzadovat_schvalenie_akcie=bool(sec.get("vyzadovat_schvalenie_akcie", True)),
            rezim_len_na_citanie=bool(sec.get("rezim_len_na_citanie", True)),
        ),
        sukromie=SukromieKonfiguracia(
            dlhodoba_pamat_povolena=bool(privacy.get("dlhodoba_pamat_povolena", False)),
        ),
    )
