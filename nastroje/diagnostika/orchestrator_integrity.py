#!/usr/bin/env python3
"""ELA-AV0.1: koordinovaná inventarizácia, validácia a plánovanie."""

from __future__ import annotations

import ast
import hashlib
import json
import os
import subprocess
import sys
import time
import tomllib
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REPORT = ROOT / "dokumentacia" / "orchestrator_integrity.json"
CONFIG = ROOT / "konfiguracia" / "vychodzie_hodnoty.toml"
MANIFEST = ROOT / "dokumentacia" / "manifest_korenovy.txt"
DRIVER = ROOT / "riadiaci_beh.py"

IGNORED = {
    ".git", "__pycache__", ".venv", "venv", "node_modules",
    ".pytest_cache", ".mypy_cache", "dist", "build",
}

# Závislosti vyjadrujú poradie overovania, nie tvrdenie,
# že dané subsystémy už sú implementované.
PHASES = {
    "inventarizacia": [],
    "konfiguracia": ["inventarizacia"],
    "staticka_analyza": ["inventarizacia"],
    "bezpecnost": ["inventarizacia", "konfiguracia"],
    "testy": ["staticka_analyza", "konfiguracia"],
    "riadiaci_cyklus": ["bezpecnost", "testy"],
    "report": ["riadiaci_cyklus"],
}

def now():
    return datetime.now(timezone.utc).isoformat()

def relative(path):
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)

def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()

def files_under(root):
    result = []
    if not root.exists():
        return result
    for current, dirs, names in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in IGNORED)
        for name in sorted(names):
            path = Path(current) / name
            if path.is_file():
                result.append(path)
    return result

def topo_sort(graph):
    remaining = {k: list(v) for k, v in graph.items()}
    ordered = []
    for node, deps in remaining.items():
        unknown = [dep for dep in deps if dep not in remaining]
        if unknown:
            raise ValueError(f"{node}: neznáme závislosti {unknown}")
    while remaining:
        ready = [k for k in graph if k in remaining and not remaining[k]]
        if not ready:
            raise ValueError("Cyklus v grafe fáz.")
        for node in ready:
            ordered.append(node)
            del remaining[node]
        done = set(ordered)
        for deps in remaining.values():
            deps[:] = [dep for dep in deps if dep not in done]
    return ordered

def check_syntax(pyfiles):
    checked = 0
    errors = []
    for path in pyfiles:
        try:
            source = path.read_text(encoding="utf-8")
            ast.parse(source, filename=relative(path))
            checked += 1
        except Exception as exc:
            errors.append({
                "subor": relative(path),
                "chyba": f"{type(exc).__name__}: {exc}",
            })
    return {"skontrolovane": checked, "chyby": errors,
            "stav": "OK" if not errors else "CHYBA"}

def check_config():
    if not CONFIG.is_file():
        return {"stav": "CHYBA", "chyba": "Konfigurácia chýba."}
    try:
        data = tomllib.loads(CONFIG.read_text(encoding="utf-8"))
        security = data.get("bezpecnost", {})
        return {
            "stav": "OK",
            "projekt": data.get("projekt", {}).get("nazov"),
            "bezpecnost": {
                "externe_modely": security.get("externe_modely"),
                "hardverove_akcie": security.get("hardverove_akcie"),
                "vyzadovat_schvalenie_akcie":
                    security.get("vyzadovat_schvalenie_akcie"),
            },
            "upozornenia": [
                key for key in (
                    "externe_modely",
                    "hardverove_akcie",
                    "vyzadovat_schvalenie_akcie",
                )
                if key not in security
            ],
        }
    except Exception as exc:
        return {"stav": "CHYBA",
                "chyba": f"{type(exc).__name__}: {exc}"}

def check_manifest():
    if not MANIFEST.is_file():
        return {"stav": "CHYBA", "chyba": "Manifest chýba."}
    try:
        content = MANIFEST.read_text(encoding="utf-8")
        if not content.strip():
            return {"stav": "CHYBA", "chyba": "Manifest je prázdny."}
        return {
            "stav": "OK",
            "riadky": len(content.splitlines()),
            "sha256": hashlib.sha256(
                content.encode("utf-8")
            ).hexdigest(),
        }
    except Exception as exc:
        return {"stav": "CHYBA", "chyba": str(exc)}

def check_contracts(pyfiles):
    found_classes = set()
    found_functions = set()
    errors = []
    for path in pyfiles:
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                found_classes.add(node.name)
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                found_functions.add(node.name)

    required_classes = {"Krok", "Plan", "VysledokValidacie"}
    required_functions = {"validuj_plan"}
    missing_classes = sorted(required_classes - found_classes)
    missing_functions = sorted(required_functions - found_functions)

    if missing_classes:
        errors.append("Chýbajú triedy: " + ", ".join(missing_classes))
    if missing_functions:
        errors.append("Chýbajú funkcie: " + ", ".join(missing_functions))

    return {
        "stav": "OK" if not errors else "CHYBA",
        "najdene_triedy": sorted(required_classes & found_classes),
        "najdene_funkcie": sorted(required_functions & found_functions),
        "chyby": errors,
    }

def run_command(command, timeout=180):
    start = time.monotonic()
    try:
        proc = subprocess.run(
            command,
            cwd=ROOT,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=timeout,
            check=False,
            env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
        )
        output = proc.stdout or ""
        return {
            "navratovy_kod": proc.returncode,
            "trvanie_sekundy": round(time.monotonic() - start, 3),
            "vystup_poslednych_40_riadkov": output.splitlines()[-40:],
            "stav": "OK" if proc.returncode == 0 else "CHYBA",
        }
    except subprocess.TimeoutExpired:
        return {
            "navratovy_kod": None,
            "stav": "TIMEOUT",
            "chyba": f"Príkaz prekročil limit {timeout} sekúnd.",
        }
    except Exception as exc:
        return {
            "navratovy_kod": None,
            "stav": "CHYBA",
            "chyba": f"{type(exc).__name__}: {exc}",
        }

def main():
    started = time.monotonic()
    report = {
        "projekt": "ELA-AV0.1",
        "typ": "integrated_read_only_audit",
        "cas_utc": now(),
        "rezim": "analýza a validácia; bez automatických opráv",
        "fazy": {},
        "obmedzenia": [
            "Úspešná syntax ani testy nedokazujú úplnosť systému.",
            "Manifest sa kontroluje na existenciu a obsah, nie na úplnosť.",
            "Nevykonávajú sa hardvérové akcie ani volania externých modelov.",
            "Neznáme moduly sa automaticky negenerujú ani neprepisujú.",
        ],
    }

    try:
        phase_order = topo_sort(PHASES)
        report["poradie_faz"] = phase_order
    except Exception as exc:
        report["poradie_faz"] = []
        report["chyba_grafu_faz"] = str(exc)

    all_files = files_under(ROOT)
    pyfiles = [p for p in all_files if p.suffix == ".py"]
    directories = [
        p for p in ROOT.rglob("*")
        if p.is_dir() and not any(part in IGNORED for part in p.parts)
    ]
    report["inventar"] = {
        "pocet_suborov": len(all_files),
        "pocet_python_suborov": len(pyfiles),
        "pocet_adresarov": len(directories),
        "python_podla_adresarov": dict(sorted(Counter(
            relative(p).split("/", 1)[0] for p in pyfiles
        ).items())),
    }
    report["fazy"]["inventarizacia"] = "OK"

    report["konfiguracia"] = check_config()
    report["fazy"]["konfiguracia"] = report["konfiguracia"]["stav"]

    report["manifest"] = check_manifest()
    report["fazy"]["manifest"] = report["manifest"]["stav"]

    report["staticka_analyza"] = check_syntax(pyfiles)
    report["fazy"]["staticka_analyza"] = report["staticka_analyza"]["stav"]

    report["kontrakty"] = check_contracts(pyfiles)
    report["fazy"]["kontrakty"] = report["kontrakty"]["stav"]

    report["testy"] = run_command([
        sys.executable, "-m", "unittest", "discover",
        "-s", "testy/jednotkove", "-v",
    ])
    report["fazy"]["testy"] = report["testy"]["stav"]

    if DRIVER.is_file():
        report["riadiaci_cyklus"] = run_command(
            [sys.executable, str(DRIVER)]
        )
    else:
        report["riadiaci_cyklus"] = {
            "stav": "CHYBA", "chyba": "riadiaci_beh.py chýba."
        }
    report["fazy"]["riadiaci_cyklus"] = report["riadiaci_cyklus"]["stav"]

    # Pripravenosť fáz sa odvodzuje od reálnych výsledkov kontrol.
    # Nie je to tvrdenie o dokončení všetkých subsystémov.
    blocking = [
        name for name, state in report["fazy"].items()
        if state != "OK" and name != "inventarizacia"
    ]
    report["blokatory"] = blocking
    report["odporucany_dalsi_krok"] = (
        "Analyzovať prvý blokujúci výsledok a opraviť ho po schválení."
        if blocking else
        "Rozšíriť kontrakty manifestu a doplniť testy chýbajúcich subsystémov."
    )

    report["trvanie_sekundy"] = round(time.monotonic() - started, 3)
    report["celkovy_stav"] = (
        "OK" if not blocking and not report.get("chyba_grafu_faz")
        else "VYZADUJE_POZORNOST"
    )

    REPORT.parent.mkdir(parents=True, exist_ok=True)
    temp = REPORT.with_suffix(".json.tmp")
    temp.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    os.replace(temp, REPORT)

    print("=== ELA-AV0.1 INTEGROVANÝ AUDIT ===")
    print("Súbory:", report["inventar"]["pocet_suborov"])
    print("Python:", report["inventar"]["pocet_python_suborov"])
    for name, state in report["fazy"].items():
        print(f"{name}: {state}")
    print("Celkový stav:", report["celkovy_stav"])
    print("Blokátory:", ", ".join(blocking) if blocking else "žiadne")
    print("Ďalší krok:", report["odporucany_dalsi_krok"])
    print("Report:", REPORT.relative_to(ROOT))
    print("Zmeny zdrojového kódu: žiadne")

    return 0 if report["celkovy_stav"] == "OK" else 1

if __name__ == "__main__":
    raise SystemExit(main())
