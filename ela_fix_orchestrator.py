#!/usr/bin/env python3
"""
ELA-AV0.1 – Minimálna bezpečná oprava orchestrátora
+ forenzné porovnanie + verifikácia
(bez /tmp – všetko v projekte)
"""
import ast
import hashlib
import sys
from pathlib import Path

ROOT = Path.home() / "ELA-AV0.1"
ORCH = ROOT / "behove_prostredie" / "orchestrator.py"
BACKUP_PYC = ROOT / ".backup" / "orchestrator.pyc"
CURRENT_PYC = ROOT / "behove_prostredie" / "__pycache__" / "orchestrator.cpython-314.pyc"

def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else "MISSING"

print("=" * 80)
print("ELA FORENZNÁ OPRAVA + VERIFIKÁCIA")
print("=" * 80)

print(f"orchestrator.py     : {ORCH.stat().st_size:6d} B  {sha256(ORCH)}")
print(f"backup .pyc         : {BACKUP_PYC.stat().st_size:6d} B  {sha256(BACKUP_PYC)}")
print(f"current .pyc        : {CURRENT_PYC.stat().st_size:6d} B  {sha256(CURRENT_PYC)}")

# 1. Kontrola aktuálneho zdrojového kódu
src = ORCH.read_text(encoding="utf-8")
print("\n--- Kontrola importu SpravcaPoznatkov ---")

tree = ast.parse(src)
imported = False
for node in ast.walk(tree):
    if isinstance(node, ast.ImportFrom) and any(getattr(a, "name", None) == "SpravcaPoznatkov" for a in node.names):
        imported = True
        print(f"IMPORT NÁJDENÝ: from {node.module} import SpravcaPoznatkov")
        break

if "SpravcaPoznatkov" in src and not imported:
    print("POUŽÍVA SA, ALE NIE JE IMPORTOVANÝ → NameError")
elif not imported:
    print("SpravcaPoznatkov sa v súbore nenachádza")

# 2. Oprava – pridanie chýbajúceho importu
FIXED_IMPORT = "from ucenie.sprava_poznatkov.spravca import SpravcaPoznatkov\n"

if "from ucenie.sprava_poznatkov.spravca import SpravcaPoznatkov" not in src:
    lines = src.splitlines(keepends=True)
    insert_at = 0
    for i, line in enumerate(lines):
        if line.startswith("from ") or line.startswith("import "):
            insert_at = i + 1
    lines.insert(insert_at, FIXED_IMPORT)
    new_src = "".join(lines)
    ORCH.write_text(new_src, encoding="utf-8")
    print(f"\nOPRAVA VYKONANÁ: import pridaný okolo riadku {insert_at}")
else:
    print("\nImport už existuje – žiadna zmena")

# 3. Overenie syntaxe
try:
    ast.parse(ORCH.read_text(encoding="utf-8"))
    print("SYNTAX OK")
except SyntaxError as e:
    print(f"SYNTAX CHYBA: {e}")
    sys.exit(1)

# 4. Runtime test
print("\n--- Runtime test ---")
sys.path.insert(0, str(ROOT))
try:
    # force reload
    if "behove_prostredie.orchestrator" in sys.modules:
        del sys.modules["behove_prostredie.orchestrator"]
    from behove_prostredie.orchestrator import SystemELA
    print("IMPORT SystemELA: OK")
    ela = SystemELA(testovaci_rezim=True)
    print("SystemELA(testovaci_rezim=True): OK")
    vysl = ela.spracuj_pozadavku(
        "Ahoj ELA, forenzný test po oprave",
        identifikator_relacie="fix-test"
    )
    print(f"spracuj_pozadavku: uspesna={getattr(vysl, 'uspesna', '?')} stav={getattr(vysl, 'stav', '?')}")
    ela.ukonci()
    print("ukonci(): OK")
except Exception as e:
    print(f"RUNTIME CHYBA: {type(e).__name__}: {e}")
    import traceback
    traceback.print_exc()

print("\n" + "=" * 80)
print("OPRAVA DOKONČENÁ")
print(f"Nový hash orchestrator.py: {sha256(ORCH)}")
print("=" * 80)
