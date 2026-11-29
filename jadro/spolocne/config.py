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
class PamatovaKonfiguracia:
    dlhodoba_povolena: bool = True
    cesta_dlhodoba: str = "ulozisko/data/dlhodoba_pamat.json"


@dataclass(frozen=True)
class KonfiguraciaSystemu:
    koren: Path
    bezpecnost: BezpecnostnaKonfiguracia
    pamat: PamatovaKonfiguracia = PamatovaKonfiguracia()


def nacitaj_konfiguraciu(koren: Path) -> KonfiguraciaSystemu:
    cfg_path = koren / "konfiguracia" / "vychodzie_hodnoty.toml"
    sec = {}
    pamat_sec = {}
    if cfg_path.is_file():
        with cfg_path.open("rb") as f:
            data = tomllib.load(f)
        sec = data.get("bezpecnost", {})
        pamat_sec = data.get("pamat", {})
    return KonfiguraciaSystemu(
        koren=koren,
        bezpecnost=BezpecnostnaKonfiguracia(
            externe_modely=bool(sec.get("externe_modely", False)),
            hardverove_akcie=bool(sec.get("hardverove_akcie", False)),
            vyzadovat_schvalenie_akcie=bool(sec.get("vyzadovat_schvalenie_akcie", True)),
        ),
        pamat=PamatovaKonfiguracia(
            dlhodoba_povolena=bool(pamat_sec.get("dlhodoba_povolena", True)),
            cesta_dlhodoba=str(pamat_sec.get("cesta_dlhodoba", "ulozisko/data/dlhodoba_pamat.json")),
        ),
    )
