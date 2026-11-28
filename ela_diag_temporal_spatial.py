#!/usr/bin/env python3
"""
ELA – Diagnostika temporal / spatial vrstiev
"""
import sys
import traceback
from pathlib import Path

ROOT = Path.home() / "ELA-AV0.1"
sys.path.insert(0, str(ROOT))

print("=" * 80)
print("DIAGNOSTIKA TEMPORAL / SPATIAL")
print("=" * 80)

# 1. Priamy import modulov
print("\n--- Priamy import ---")
try:
    from jadro.temporal.temporal_uvahovanie import TemporalnyReasoning, TemporalnyModel
    print("TemporalnyReasoning / TemporalnyModel: OK")
except Exception as e:
    print(f"Temporal import ZLYHAL: {type(e).__name__}: {e}")

try:
    from jadro.spatial.spatialni_uvahovanie import SpatialnyUvahovanie, PriestorovýModel
    print("SpatialnyUvahovanie / PriestorovýModel: OK")
except Exception as e:
    print(f"Spatial import ZLYHAL: {type(e).__name__}: {e}")

# 2. Čo má SystemELA skutočne na sebe
print("\n--- Atribúty SystemELA ---")
try:
    from behove_prostredie.orchestrator import SystemELA
    ela = SystemELA(testovaci_rezim=True)
    attrs = [a for a in dir(ela) if not a.startswith("_")]
    print("Všetky verejné atribúty:")
    for a in sorted(attrs):
        val = getattr(ela, a)
        print(f"  {a:30s} {type(val).__name__}")
    ela.ukonci()
except Exception as e:
    print(f"CHYBA pri SystemELA: {type(e).__name__}: {e}")
    traceback.print_exc()

# 3. Kontrola zdrojového kódu orchestrátora
print("\n--- Hľadanie temporal/spatial v orchestrator.py ---")
orch = ROOT / "behove_prostredie" / "orchestrator.py"
text = orch.read_text(encoding="utf-8")
for needle in ["TemporalnyReasoning", "SpatialnyUvahovanie", "temporalny_uvahovanie", "spatialny_uvahovanie"]:
    count = text.count(needle)
    print(f"{needle:30s}: {count} výskytov")

print("=" * 80)
