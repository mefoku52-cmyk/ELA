"""Validácia API požiadaviek."""
from __future__ import annotations

from typing import Tuple


def validuj_pozadavku(obsah: str, typ_vstupu: str) -> Tuple[bool, str]:
    if typ_vstupu not in ("text", "audio", "image"):
        return False, "Nepodporovaný typ vstupu."
    if not isinstance(obsah, str):
        return False, "Obsah musí byť text."
    if not obsah.strip():
        return False, "Prázdny vstup nie je povolený."
    if len(obsah) > 20000:
        return False, "Vstup prekročil maximálnu dĺžku."
    return True, "OK"
