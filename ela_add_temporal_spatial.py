#!/usr/bin/env python3
"""
ELA – Bezpečné doplnenie inicializácie temporal a spatial do orchestrátora
"""
from pathlib import Path

ROOT = Path.home() / "ELA-AV0.1"
ORCH = ROOT / "behove_prostredie" / "orchestrator.py"

src = ORCH.read_text(encoding="utf-8")

# 1. Pridanie importov (ak chýbajú)
IMPORTS = [
    "from jadro.temporal.temporal_uvahovanie import TemporalnyReasoning, TemporalnyModel\n",
    "from jadro.spatial.spatialni_uvahovanie import SpatialnyUvahovanie, PriestorovýModel\n",
]

lines = src.splitlines(keepends=True)
insert_idx = 0
for i, line in enumerate(lines):
    if line.startswith("from ") or line.startswith("import "):
        insert_idx = i + 1

for imp in reversed(IMPORTS):
    if imp.strip() not in src:
        lines.insert(insert_idx, imp)
        print(f"Pridaný import: {imp.strip()}")

# 2. Pridanie inicializácie do __init__ (za poznatky)
new_lines = []
in_init = False
added = False
for line in lines:
    new_lines.append(line)
    if "def __init__" in line:
        in_init = True
    if in_init and "self.poznatky" in line and not added:
        new_lines.append("\n")
        new_lines.append("        # Temporal a spatial vrstvy\n")
        new_lines.append("        self.temporalny_uvahovanie = TemporalnyReasoning()\n")
        new_lines.append("        self.temporalny_model = TemporalnyModel()\n")
        new_lines.append("        self.spatialny_uvahovanie = SpatialnyUvahovanie()\n")
        new_lines.append("        self.priestorovy_model = PriestorovýModel()\n")
        added = True
        print("Pridaná inicializácia temporal/spatial do __init__")

if added:
    ORCH.write_text("".join(new_lines), encoding="utf-8")
    print("Súbor uložený.")
else:
    print("Inicializácia už existuje alebo sa nenašiel vhodný bod.")

print("Hotovo.")
