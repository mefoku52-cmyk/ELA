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
    dlhodoba_povolena: bool = False
    cesta_dlhodoba: str = "ulozisko/data/dlhodoba_pamat.json"


@dataclass(frozen=True)
class KonfiguraciaSystemu:
    koren: Path
    bezpecnost: BezpecnostnaKonfiguracia
    externy_model: ExternyModelKonfiguracia = field(default_factory=ExternyModelKonfiguracia)
    pamat: PamatovaKonfiguracia = PamatovaKonfiguracia()
    sukromie_dlhodoba_pamat_povolena: bool | None = None
    pamat_explicitna: bool = False


def nacitaj_konfiguraciu(koren: Path) -> KonfiguraciaSystemu:
    cfg_path = koren / "konfiguracia" / "vychodzie_hodnoty.toml"
    sec = {}
    pamat_sec = {}
    sukromie_sec = {}
    externy_sec = {}
    if cfg_path.is_file():
        with cfg_path.open("rb") as f:
            data = tomllib.load(f)
        sec = data.get("bezpecnost", {})
        externy_sec = data.get("externy_model", {})
        pamat_sec = data.get("pamat", {})
        sukromie_sec = data.get("sukromie", {})
    return KonfiguraciaSystemu(
        koren=koren,
        bezpecnost=BezpecnostnaKonfiguracia(
            externe_modely=bool(sec.get("externe_modely", False)),
            hardverove_akcie=bool(sec.get("hardverove_akcie", False)),
            vyzadovat_schvalenie_akcie=bool(sec.get("vyzadovat_schvalenie_akcie", True)),
            rezim_len_na_citanie=bool(sec.get("rezim_len_na_citanie", True)),
        ),
        externy_model=ExternyModelKonfiguracia(
            povoleny=bool(externy_sec.get("povoleny", False)),
            model=str(externy_sec.get("model", "default")),
            timeout_s=float(externy_sec.get("timeout_s", 15.0)),
            max_vystup_znakov=int(externy_sec.get("max_vystup_znakov", 2000)),
            base_url=str(externy_sec.get("base_url", "http://127.0.0.1:8000/v1")),
        ),
        pamat=PamatovaKonfiguracia(
            dlhodoba_povolena=bool(pamat_sec.get("dlhodoba_povolena", sukromie_sec.get("dlhodoba_pamat_povolena", False))),
            cesta_dlhodoba=str(pamat_sec.get("cesta_dlhodoba", "ulozisko/data/dlhodoba_pamat.json")),
        ),
        sukromie_dlhodoba_pamat_povolena=(bool(sukromie_sec["dlhodoba_pamat_povolena"]) if "dlhodoba_pamat_povolena" in sukromie_sec else None),
        pamat_explicitna="dlhodoba_povolena" in pamat_sec,
    )
