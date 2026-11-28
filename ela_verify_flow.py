#!/usr/bin/env python3
"""
ELA-AV0.1 – Hlbšia verifikácia hlavného toku + kontrola volaní
"""
import sys
import traceback
from pathlib import Path

ROOT = Path.home() / "ELA-AV0.1"
sys.path.insert(0, str(ROOT))

print("=" * 80)
print("ELA – VERIFIKÁCIA HLAVNÉHO TOKU")
print("=" * 80)

try:
    from behove_prostredie.orchestrator import SystemELA
    print("IMPORT OK")

    ela = SystemELA(testovaci_rezim=True)
    print("INŠTANCIA OK")

    # 1. Jednoduchá požiadavka
    v1 = ela.spracuj_pozadavku("Ahoj ELA", identifikator_relacie="v1")
    print(f"1. jednoduchá: uspesna={v1.uspesna} stav={v1.stav}")

    # 2. Požiadavka s kontextom
    v2 = ela.spracuj_pozadavku("Čo si povedala predtým?", identifikator_relacie="v1")
    print(f"2. s kontextom: uspesna={v2.uspesna} stav={v2.stav}")

    # 3. Kontrola atribútov výsledku
    print(f"   kroky: {len(getattr(v2, 'kroky', []))}")
    meta = getattr(v2, 'metadata', {})
    print(f"   metadata kľúče: {list(meta.keys()) if isinstance(meta, dict) else 'N/A'}")

    # 4. Kontrola, či sú temporal/spatial inicializované
    print("\n--- Kontrola komponentov ---")
    for attr in ["temporalny_uvahovanie", "spatialny_uvahovanie", "kognicia", "metakognicia", "pamat", "rozhodovac", "poznatky"]:
        obj = getattr(ela, attr, None)
        print(f"{attr:25s}: {'OK' if obj is not None else 'CHÝBA'} ({type(obj).__name__ if obj else '-'})")

    ela.ukonci()
    print("\nUKONČENIE OK")

except Exception as e:
    print(f"CHYBA: {type(e).__name__}: {e}")
    traceback.print_exc()

print("=" * 80)
