#!/usr/bin/env python3
"""Riadiaci cyklus ELA-AV0.1: audit, kontrakty, testy a vyhodnotenie."""

from __future__ import annotations

import ast
import json
import subprocess
import sys
import time
import tomllib
from pathlib import Path

ROOT = Path.home() / "ELA-AV0.1"
REPORT = ROOT / "dokumentacia" / "vyhodnotenie_behu.json"
MANIFEST = ROOT / "dokumentacia" / "manifest_korenovy.txt"
CONFIG = ROOT / "konfiguracia" / "vychodzie_hodnoty.toml"
CORE = ROOT / "jadro" / "planovanie" / "model_planu.py"
TEST_DIR = ROOT / "testy" / "jednotkove"

EXCLUDED = {".git", "__pycache__", ".venv", "venv", "node_modules"}

def log(name: str, value: object) -> None:
    print(f"{name}: {value}", flush=True)

def project_files() -> list[Path]:
    result = []
    for path in ROOT.rglob("*"):
        if not path.is_file():
            continue
        if any(part in EXCLUDED for part in path.parts):
            continue
        if path == REPORT:
            continue
        result.append(path)
    return sorted(result)

def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")

def execute_tests() -> dict:
    if not TEST_DIR.is_dir():
        return {
            "stav": "BLOKOVANE",
            "dovod": "Adresar jednotkovych testov neexistuje",
        }

    result = subprocess.run(
        [
            sys.executable, "-m", "unittest", "discover",
            "-s", str(TEST_DIR), "-p", "test_*.py", "-v",
        ],
        cwd=ROOT,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )
    print(result.stdout, end="", flush=True)
    return {
        "stav": "OK" if result.returncode == 0 else "CHYBA",
        "navratovy_kod": result.returncode,
        "vystup": result.stdout[-12000:],
    }

def inspect_python(files: list[Path]) -> dict:
    errors = []
    modules = []
    for path in files:
        if path.suffix != ".py":
            continue
        try:
            tree = ast.parse(read_text(path), filename=str(path))
            modules.append({
                "subor": path.relative_to(ROOT).as_posix(),
                "triedy": [
                    n.name for n in tree.body if isinstance(n, ast.ClassDef)
                ],
                "funkcie": [
                    n.name for n in tree.body
                    if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
                ],
            })
        except (SyntaxError, UnicodeError, OSError) as exc:
            errors.append({
                "subor": path.relative_to(ROOT).as_posix(),
                "chyba": str(exc),
            })
    return {
        "stav": "OK" if not errors else "CHYBA",
        "pocet_python_suborov": len(modules) + len(errors),
        "chyby": errors,
        "moduly": modules,
    }

def inspect_configuration() -> dict:
    if not CONFIG.is_file():
        return {"stav": "BLOKOVANE", "dovod": "Konfiguracia chyba"}
    try:
        data = tomllib.loads(read_text(CONFIG))
        return {
            "stav": "OK",
            "sekcie": sorted(data.keys()),
            "konfiguracia_nacitana": True,
        }
    except (tomllib.TOMLDecodeError, UnicodeError, OSError) as exc:
        return {"stav": "CHYBA", "dovod": str(exc)}

def inspect_manifest() -> dict:
    if not MANIFEST.is_file():
        return {"stav": "BLOKOVANE", "dovod": "Manifest chyba"}
    try:
        content = read_text(MANIFEST)
        return {
            "stav": "OK" if content.strip() else "CHYBA",
            "pocet_riadkov": len(content.splitlines()),
            "prazdny": not bool(content.strip()),
        }
    except (UnicodeError, OSError) as exc:
        return {"stav": "CHYBA", "dovod": str(exc)}

def inspect_planner() -> dict:
    if not CORE.is_file():
        return {"stav": "BLOKOVANE", "dovod": "Modul planovania chyba"}
    try:
        namespace = {}
        # Import modulu je nahradeny kontrolou AST; kód sa tu nespúšťa.
        tree = ast.parse(read_text(CORE), filename=str(CORE))
        names = {n.name for n in tree.body if isinstance(n, ast.ClassDef)}
        functions = {
            n.name for n in tree.body
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
        }
        required_classes = {"Krok", "Plan", "VysledokValidacie"}
        required_functions = {"validuj_plan"}
        missing = {
            "triedy": sorted(required_classes - names),
            "funkcie": sorted(required_functions - functions),
        }
        ok = not missing["triedy"] and not missing["funkcie"]
        return {
            "stav": "OK" if ok else "BLOKOVANE",
            "triedy": sorted(names),
            "funkcie": sorted(functions),
            "chybajuce": missing,
        }
    except (SyntaxError, UnicodeError, OSError) as exc:
        return {"stav": "CHYBA", "dovod": str(exc)}

def main() -> int:
    if not ROOT.is_dir():
        log("CHYBA", f"Projekt neexistuje: {ROOT}")
        return 2

    started = time.time()
    print("=== ELA-AV0.1: RIADIACI CYKLUS ===", flush=True)
    print("Rezim: lokalna analyza a overovanie", flush=True)

    files = project_files()
    log("POCET_SUBOROV", len(files))

    print("\n=== A. STATICKA ANALYZA ===", flush=True)
    syntax = inspect_python(files)
    log("SYNTAX", syntax["stav"])
    log("PYTHON_SUBOROV", syntax["pocet_python_suborov"])
    log("SYNTAX_CHYB", len(syntax["chyby"]))

    print("\n=== B. KONFIGURACIA ===", flush=True)
    config = inspect_configuration()
    log("KONFIGURACIA", config["stav"])

    print("\n=== C. MANIFEST ===", flush=True)
    manifest = inspect_manifest()
    log("MANIFEST", manifest["stav"])

    print("\n=== D. KONTRAKT PLANOVANIA ===", flush=True)
    planner = inspect_planner()
    log("PLANOVANIE", planner["stav"])
    log("TRIEDY", planner.get("triedy", []))
    log("FUNKCIE", planner.get("funkcie", []))

    print("\n=== E. JEDNOTKOVE TESTY ===", flush=True)
    tests = execute_tests()

    phases = {
        "staticka_analyza": syntax,
        "konfiguracia": config,
        "manifest": manifest,
        "kontrakt_planovania": planner,
        "jednotkove_testy": tests,
    }

    # Fázy sa vyhodnocujú spoločne, ale zápisy do rovnakých súborov
    # sa nevykonávajú paralelne. Automatické opravy zatiaľ nie sú povolené.
    statuses = [phase.get("stav") for phase in phases.values()]
    all_ok = bool(statuses) and all(status == "OK" for status in statuses)

    report = {
        "projekt": ROOT.name,
        "stav": "OK" if all_ok else "VYŽADUJE_POZORNOSŤ",
        "fazy": phases,
        "implementacne_obmedzenia": [
            "Automaticke generovanie nepopisanych modulov nie je povolene",
            "Automaticke opravy zdrojoveho kodu nie su povolene",
            "Externe modely a volania nie su pouzite",
            "Planovane akcie sa nevykonavaju",
            "Zalohy a duplikaty sa nevytvaraju",
        ],
        "cas_zaciatku_unix": started,
        "cas_konca_unix": time.time(),
    }
    report["trvanie_sekundy"] = round(
        report["cas_konca_unix"] - started, 3
    )

    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    print("\n=== F. ZAVERECNE VYHODNOTENIE ===", flush=True)
    for name, phase in phases.items():
        log(name.upper(), phase.get("stav", "NEOVERENE"))
    log("CELKOVY_STAV", report["stav"])
    log("REPORT", REPORT.relative_to(ROOT))
    log("ZALOHY", "NEVYTVORENE")

    return 0 if all_ok else 1

if __name__ == "__main__":
    raise SystemExit(main())
