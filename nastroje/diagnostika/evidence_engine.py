#!/usr/bin/env python3
"""Dôkazové overenie modulov ELA-AV0.1."""

from __future__ import annotations

import ast
import hashlib
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "dokumentacia" / "overenie_modulov.json"

MODULES = {
    "plan_model": {
        "path": "jadro/planovanie/model_planu.py",
        "test": "test_planovanie.py",
        "depends": [],
    },
    "dependency_graph": {
        "path": "jadro/planovanie/graf_zavislosti.py",
        "test": "test_graf_zavislosti.py",
        "depends": ["plan_model"],
    },
    "action_policy": {
        "path": "bezpecnost/ochrana_akcii/politika_akcii.py",
        "test": "test_politika_akcii.py",
        "depends": [],
    },
    "unit_tests": {
        "path": "testy/jednotkove",
        "test": None,
        "depends": ["plan_model", "dependency_graph", "action_policy"],
    },
    "integrity_orchestrator": {
        "path": "nastroje/diagnostika/orchestrator_integrity.py",
        "test": None,
        "depends": ["plan_model", "dependency_graph", "action_policy"],
        "smoke": "nastroje/diagnostika/orchestrator_integrity.py",
    },
    "manifest_engine": {
        "path": "nastroje/diagnostika/manifest_engine.py",
        "test": "test_manifest_engine.py",
        "depends": ["integrity_orchestrator"],
        "smoke": "nastroje/diagnostika/manifest_engine.py",
    },
}

def utc_now():
    return datetime.now(timezone.utc).isoformat()

def sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()

def run(command, timeout=180):
    start = time.monotonic()
    try:
        result = subprocess.run(
            command,
            cwd=ROOT,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=timeout,
            check=False,
            env={
                **os.environ,
                "PYTHONDONTWRITEBYTECODE": "1",
                "PYTHONPATH": str(ROOT),
            },
        )
        return {
            "returncode": result.returncode,
            "status": "PASS" if result.returncode == 0 else "FAIL",
            "seconds": round(time.monotonic() - start, 3),
            "output_tail": (result.stdout or "").splitlines()[-20:],
        }
    except subprocess.TimeoutExpired:
        return {
            "returncode": None,
            "status": "TIMEOUT",
            "seconds": round(time.monotonic() - start, 3),
        }
    except Exception as exc:
        return {
            "returncode": None,
            "status": "ERROR",
            "error": f"{type(exc).__name__}: {exc}",
        }

def check_syntax():
    checked = 0
    errors = []
    for folder in ("jadro", "bezpecnost", "testy", "nastroje"):
        base = ROOT / folder
        if not base.exists():
            continue
        for path in base.rglob("*.py"):
            if "__pycache__" in path.parts:
                continue
            try:
                ast.parse(
                    path.read_text(encoding="utf-8"),
                    filename=str(path.relative_to(ROOT)),
                )
                checked += 1
            except Exception as exc:
                errors.append({
                    "file": str(path.relative_to(ROOT)),
                    "error": f"{type(exc).__name__}: {exc}",
                })
    return {
        "status": "PASS" if not errors else "FAIL",
        "files_checked": checked,
        "errors": errors,
    }

def main():
    started = time.monotonic()
    report = {
        "project": "ELA-AV0.1",
        "generated_at_utc": utc_now(),
        "mode": "read_only_evidence_verification",
        "syntax": check_syntax(),
        "module_results": {},
    }

    # Každý modul sa overuje samostatnými testami alebo smoke testom.
    for module_id, spec in MODULES.items():
        path = ROOT / spec["path"]
        result = {
            "path": spec["path"],
            "exists": path.exists(),
            "dependencies": spec["depends"],
            "evidence": [],
            "status": "UNVERIFIED",
        }

        if not path.exists():
            result["status"] = "MISSING"
            report["module_results"][module_id] = result
            continue

        if path.is_file():
            try:
                source = path.read_text(encoding="utf-8")
                ast.parse(source, filename=spec["path"])
                result["sha256"] = sha256(path)
                result["syntax"] = "PASS"
                result["evidence"].append("Súbor čitateľný; AST parsovanie úspešné.")
            except Exception as exc:
                result["status"] = "SYNTAX_ERROR"
                result["error"] = f"{type(exc).__name__}: {exc}"
                report["module_results"][module_id] = result
                continue

        if spec.get("test"):
            test_result = run([
                sys.executable, "-m", "unittest", "discover",
                "-s", "testy/jednotkove",
                "-p", spec["test"],
                "-v",
            ])
            result["test_result"] = test_result
            if test_result["status"] == "PASS":
                result["evidence"].append(
                    f'Všetky testy v {spec["test"]} prešli.'
                )
            else:
                result["status"] = "TEST_FAILED"

        if spec.get("smoke"):
            smoke = run([sys.executable, spec["smoke"]])
            result["smoke_result"] = smoke
            if smoke["status"] == "PASS":
                result["evidence"].append("Smoke test nástroja prešiel.")
            else:
                result["status"] = "SMOKE_FAILED"

        if result["status"] == "UNVERIFIED":
            if result.get("test_result", {}).get("status") == "PASS":
                result["status"] = "VERIFIED"
            elif result.get("smoke_result", {}).get("status") == "PASS":
                result["status"] = "VERIFIED"

        report["module_results"][module_id] = result

    # Súhrn celého testovacieho balíka.
    report["full_test_suite"] = run([
        sys.executable, "-m", "unittest", "discover",
        "-s", "testy/jednotkove", "-v",
    ])

    # Celá úspešná sada je dôkazom pre modul unit_tests.
    # Pripravenosť READY sa následne stále riadi závislosťami.
    unit_tests = report["module_results"]["unit_tests"]
    unit_tests["test_suite_result"] = report["full_test_suite"]
    if report["full_test_suite"]["status"] == "PASS":
        unit_tests["evidence"].append(
            "Celá sada jednotkových testov prešla cez unittest discover."
        )
        if unit_tests["status"] == "UNVERIFIED":
            unit_tests["status"] = "VERIFIED"
    else:
        unit_tests["status"] = "TEST_FAILED"

    # Pripravenosť sa odvodzuje aj od závislostí.
    # Stav READY sa neprideľuje iba podľa existencie súboru.
    changed = True
    while changed:
        changed = False
        for module_id, spec in MODULES.items():
            item = report["module_results"][module_id]
            if item["status"] != "VERIFIED":
                continue
            if any(
                report["module_results"].get(dep, {}).get("status") != "READY"
                for dep in spec["depends"]
            ):
                continue
            item["status"] = "READY"
            changed = True

    # Integračný balík sa považuje za úspešný len vtedy, keď prejde
    # statická analýza aj celý testovací balík.
    report["summary"] = {
        "modules": len(MODULES),
        "ready": sum(
            item["status"] == "READY"
            for item in report["module_results"].values()
        ),
        "verified_not_ready": sum(
            item["status"] == "VERIFIED"
            for item in report["module_results"].values()
        ),
        "failed": sum(
            item["status"] in {
                "MISSING", "SYNTAX_ERROR", "TEST_FAILED", "SMOKE_FAILED"
            }
            for item in report["module_results"].values()
        ),
    }

    report["overall"] = (
        "PASS"
        if report["syntax"]["status"] == "PASS"
        and report["full_test_suite"]["status"] == "PASS"
        and report["summary"]["failed"] == 0
        else "FAIL"
    )
    report["duration_seconds"] = round(time.monotonic() - started, 3)
    report["limitations"] = [
        "READY znamená splnenie iba definovaných kontrol, nie produkčnú úplnosť.",
        "Testy dokazujú iba správanie pokryté testami.",
        "Žiadne externé modely ani hardvérové akcie sa nespúšťajú.",
        "Zdrojové moduly sa automaticky neopravujú.",
    ]

    OUT.parent.mkdir(parents=True, exist_ok=True)
    temp = OUT.with_suffix(".json.tmp")
    temp.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    os.replace(temp, OUT)

    print("=== ELA-AV0.1 EVIDENCE ENGINE ===")
    print("Syntax:", report["syntax"]["status"])
    print("Celá sada testov:", report["full_test_suite"]["status"])
    for module_id, item in report["module_results"].items():
        print(f'{module_id}: {item["status"]}')
    print("READY:", report["summary"]["ready"], "/", report["summary"]["modules"])
    print("Celkový stav:", report["overall"])
    print("Report:", OUT.relative_to(ROOT))
    print("Zdrojové moduly prepísané: 0")

    return 0 if report["overall"] == "PASS" else 1

if __name__ == "__main__":
    raise SystemExit(main())
