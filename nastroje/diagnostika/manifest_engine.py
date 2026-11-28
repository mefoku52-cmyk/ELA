#!/usr/bin/env python3
"""ELA-AV0.1: manifestový plánovač s konzervatívnym vyhodnotením."""

from __future__ import annotations

import ast
import hashlib
import json
import os
import sys
import tomllib
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "dokumentacia" / "manifest_stav.json"
CONFIG = ROOT / "konfiguracia" / "vychodzie_hodnoty.toml"

# Základný katalóg. Každý modul má konkrétnu cestu a závislosti.
# "implemented" sa nikdy nenastavuje podľa existencie adresára.
MODULES = [
    {
        "id": "plan_model",
        "path": "jadro/planovanie/model_planu.py",
        "depends": [],
        "purpose": "Model a validácia plánov.",
    },
    {
        "id": "dependency_graph",
        "path": "jadro/planovanie/graf_zavislosti.py",
        "depends": ["plan_model"],
        "purpose": "Topologické radenie fáz.",
    },
    {
        "id": "action_policy",
        "path": "bezpecnost/ochrana_akcii/politika_akcii.py",
        "depends": [],
        "purpose": "Rozhodovanie o povolení akcií.",
    },
    {
        "id": "unit_tests",
        "path": "testy/jednotkove",
        "depends": ["plan_model", "dependency_graph", "action_policy"],
        "purpose": "Testy jadra a bezpečnostnej politiky.",
        "kind": "directory",
    },
    {
        "id": "integrity_orchestrator",
        "path": "nastroje/diagnostika/orchestrator_integrity.py",
        "depends": ["plan_model", "dependency_graph", "action_policy"],
        "purpose": "Integrovaná validácia projektu.",
    },
    {
        "id": "manifest_engine",
        "path": "nastroje/diagnostika/manifest_engine.py",
        "depends": ["integrity_orchestrator"],
        "purpose": "Vyhodnotenie manifestu a ďalších úloh.",
    },
]

IGNORED = {
    ".git", "__pycache__", ".venv", "venv", "node_modules",
    ".pytest_cache", "build", "dist",
}


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def topo_sort(modules):
    graph = {m["id"]: list(m["depends"]) for m in modules}
    if len(graph) != len(modules):
        raise ValueError("Duplicitné ID modulu.")

    for name, deps in graph.items():
        unknown = sorted(set(deps) - set(graph))
        if unknown:
            raise ValueError(f"{name}: neznáme závislosti {unknown}")
        if name in deps:
            raise ValueError(f"{name}: závislosť od seba samého")

    ordered = []
    remaining = {k: list(v) for k, v in graph.items()}

    while remaining:
        ready = [
            m["id"] for m in modules
            if m["id"] in remaining and not remaining[m["id"]]
        ]
        if not ready:
            raise ValueError("Cyklus v závislostiach manifestu.")
        for name in ready:
            ordered.append(name)
            del remaining[name]
        done = set(ordered)
        for deps in remaining.values():
            deps[:] = [d for d in deps if d not in done]

    return ordered


def inspect_module(module, states):
    path = ROOT / module["path"]
    is_dir = module.get("kind") == "directory"
    exists = path.is_dir() if is_dir else path.is_file()

    result = {
        "id": module["id"],
        "path": module["path"],
        "purpose": module["purpose"],
        "depends": module["depends"],
        "exists": exists,
        "implemented": False,
        "tests_passed": False,
        "status": "MISSING",
        "evidence": [],
    }

    if not exists:
        result["evidence"].append("Cieľová cesta neexistuje.")
        return result

    if is_dir:
        tests = sorted(path.rglob("test_*.py"))
        result["test_files"] = [
            str(p.relative_to(ROOT)) for p in tests
        ]
        result["implemented"] = bool(tests)
        result["status"] = "PRESENT_UNVERIFIED" if tests else "EMPTY_OR_UNTESTED"
    else:
        try:
            source = path.read_text(encoding="utf-8")
            ast.parse(source, filename=module["path"])
            result["syntax"] = "OK"
            result["sha256"] = digest(path)
            result["lines"] = len(source.splitlines())
            result["implemented"] = bool(source.strip())
            result["status"] = (
                "PRESENT_UNVERIFIED" if source.strip() else "EMPTY"
            )
            result["evidence"].append("Súbor existuje a syntax je platná.")
        except Exception as exc:
            result["syntax"] = "ERROR"
            result["status"] = "SYNTAX_ERROR"
            result["evidence"].append(
                f"{type(exc).__name__}: {exc}"
            )

    blocked = [
        dep for dep in module["depends"]
        if states.get(dep) not in {"PRESENT_UNVERIFIED", "READY"}
    ]
    if blocked:
        result["blocked_by"] = blocked
        result["status"] = "BLOCKED"

    return result


def main():
    try:
        order = topo_sort(MODULES)
    except Exception as exc:
        print("CHYBA MANIFESTU:", exc)
        return 2

    config_state = "UNKNOWN"
    config_flags = {}
    if CONFIG.is_file():
        try:
            cfg = tomllib.loads(CONFIG.read_text(encoding="utf-8"))
            sec = cfg.get("bezpecnost", {})
            config_flags = {
                "externe_modely": sec.get("externe_modely"),
                "hardverove_akcie": sec.get("hardverove_akcie"),
                "vyzadovat_schvalenie_akcie":
                    sec.get("vyzadovat_schvalenie_akcie"),
            }
            config_state = "OK"
        except Exception as exc:
            config_state = f"ERROR: {type(exc).__name__}: {exc}"

    results = {}
    for module_id in order:
        module = next(m for m in MODULES if m["id"] == module_id)
        result = inspect_module(module, {
            key: value["status"] for key, value in results.items()
        })
        results[module_id] = result

    # Kontrolné testy sa vykonávajú mimo tohto plánovača.
    # Bez výstupu testov modul nemôže dostať READY.
    tests_dir = ROOT / "testy" / "jednotkove"
    test_files = sorted(tests_dir.glob("test_*.py")) if tests_dir.is_dir() else []
    test_inventory = {
        "count": len(test_files),
        "files": [str(p.relative_to(ROOT)) for p in test_files],
        "status": "PRESENT_NOT_EXECUTED" if test_files else "MISSING",
    }

    # Priorita: chýbajúce moduly, potom blokované a neoverené moduly.
    priorities = {
        "MISSING": 0,
        "SYNTAX_ERROR": 1,
        "BLOCKED": 2,
        "EMPTY": 3,
        "EMPTY_OR_UNTESTED": 4,
        "PRESENT_UNVERIFIED": 5,
        "READY": 6,
    }
    backlog = sorted(
        [
            {
                "id": module_id,
                "status": result["status"],
                "path": result["path"],
                "priority": priorities.get(result["status"], 9),
                "next_action": (
                    "Implementovať kontrakt a testy."
                    if result["status"] in {"MISSING", "EMPTY", "EMPTY_OR_UNTESTED"}
                    else "Overiť testami a integračným kontraktom."
                    if result["status"] != "READY"
                    else "Bez ďalšej akcie."
                ),
            }
            for module_id, result in results.items()
        ],
        key=lambda item: (item["priority"], item["id"]),
    )

    report = {
        "project": "ELA-AV0.1",
        "generated_at_utc": utc_now(),
        "mode": "read_only_manifest_evaluation",
        "config": {
            "status": config_state,
            "security_flags": config_flags,
        },
        "dependency_order": order,
        "modules": results,
        "test_inventory": test_inventory,
        "backlog": backlog,
        "summary": {
            "modules": len(results),
            "present": sum(1 for r in results.values() if r["exists"]),
            "missing": sum(1 for r in results.values() if not r["exists"]),
            "ready": sum(1 for r in results.values() if r["status"] == "READY"),
            "unverified": sum(
                1 for r in results.values()
                if r["status"] == "PRESENT_UNVERIFIED"
            ),
        },
        "limitations": [
            "Pritomnosť súboru nepreukazuje úplnú implementáciu.",
            "Testy sa v tomto nástroji nespúšťajú.",
            "READY sa neprideľuje bez samostatného dôkazu úspešných testov.",
            "Katalóg je explicitný a nepokrýva automaticky všetky adresáre.",
            "Žiadny zdrojový modul sa nevytvára ani neprepisuje.",
        ],
    }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    temp = OUT.with_suffix(".json.tmp")
    temp.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    os.replace(temp, OUT)

    print("=== ELA-AV0.1 MANIFEST ENGINE ===")
    print("Moduly:", report["summary"]["modules"])
    print("Existujúce cesty:", report["summary"]["present"])
    print("Chýbajúce cesty:", report["summary"]["missing"])
    print("READY:", report["summary"]["ready"])
    print("Neoverené:", report["summary"]["unverified"])
    print("Konfigurácia:", config_state)
    print("Testovacie súbory:", test_inventory["count"])
    print("\n=== PRIORITNÝ BACKLOG ===")
    for task in backlog:
        print(
            f'{task["priority"]} | {task["id"]} | '
            f'{task["status"]} | {task["next_action"]}'
        )
    print("\nReport:", OUT.relative_to(ROOT))
    print("Zdrojové moduly zmenené: 0")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
