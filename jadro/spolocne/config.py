"""Načítanie konfigurácie systému."""
from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class BezpecnostnaKonfiguracia:
    externe_modely: bool = False
    hardverove_akcie: bool = False
    vyzadovat_schvalenie_akcie: bool = True
    rezim_len_na_citanie: bool = True


@dataclass(frozen=True)
class ExternyModelKonfiguracia:
    povoleny: bool = False
    model: str = "default"
    timeout_s: float = 15.0
    max_vystup_znakov: int = 2000
    base_url: str = "http://127.0.0.1:8000/v1"


@dataclass(frozen=True)
class PamatovaKonfiguracia:
    dlhodoba_povolena: bool = True
    cesta_dlhodoba: str = "ulozisko/data/dlhodoba_pamat.json"


@dataclass(frozen=True)
class KonfiguraciaSystemu:
    koren: Path
    bezpecnost: BezpecnostnaKonfiguracia
    externy_model: ExternyModelKonfiguracia = field(default_factory=ExternyModelKonfiguracia)
    pamat: PamatovaKonfiguracia = PamatovaKonfiguracia()


def nacitaj_konfiguraciu(koren: Path) -> KonfiguraciaSystemu:
    cfg_path = koren / "konfiguracia" / "vychodzie_hodnoty.toml"
    sec = {}
    pamat_sec = {}
    externy_sec = {}
    if cfg_path.is_file():
        with cfg_path.open("rb") as f:
            data = tomllib.load(f)
        sec = data.get("bezpecnost", {})
        externy_sec = data.get("externy_model", {})
        pamat_sec = data.get("pamat", {})
    return KonfiguraciaSystemu(
        koren=koren,
        bezpecnost=BezpecnostnaKonfiguracia(
            externe_modely=bool(sec.get("externe_modely", False)),
            hardverove_akcie=bool(sec.get("hardverove_akcie", False)),
            vyzadovat_schvalenie_akcie=bool(sec.get("vyzadovat_schvalenie_akcie", True)),
        ),
        externy_model=ExternyModelKonfiguracia(
            povoleny=bool(externy_sec.get("povoleny", False)),
            model=str(externy_sec.get("model", "default")),
            timeout_s=float(externy_sec.get("timeout_s", 15.0)),
            max_vystup_znakov=int(externy_sec.get("max_vystup_znakov", 2000)),
            base_url=str(externy_sec.get("base_url", "http://127.0.0.1:8000/v1")),
        ),
        pamat=PamatovaKonfiguracia(
            dlhodoba_povolena=bool(pamat_sec.get("dlhodoba_povolena", True)),
            cesta_dlhodoba=str(pamat_sec.get("cesta_dlhodoba", "ulozisko/data/dlhodoba_pamat.json")),
        ),
    )
