from __future__ import annotations

import ast
import json
import os
import subprocess
import sys
import tomllib
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "dokumentacia"
OUT = DOCS / "zaverecny_audit.json"

REPORTS = {
    "manifest": DOCS / "manifest_stav.json",
    "evidence": DOCS / "overenie_modulov.json",
    "plan": DOCS / "plan_uloh.json",
    "cycle": DOCS / "rozhodovaci_cyklus.json",
    "gate": DOCS / "brana_integrity.json",
    "phases": DOCS / "evidencia_etap_18_100.json",
}

def read_json(path: Path):
    if not path.is_file():
        raise FileNotFoundError(str(path))
    return json.loads(path.read_text(encoding="utf-8"))

def check(name, ok, detail):
    return {
        "id": name,
        "status": "PASS" if ok else "FAIL",
        "detail": str(detail),
    }

def run():
    checks = []
    loaded = {}
    errors = {}

    for key, path in REPORTS.items():
        try:
            loaded[key] = read_json(path)
            checks.append(check(
                "report_" + key,
                isinstance(loaded[key], dict),
                f"Načítaný platný JSON objekt: {path.relative_to(ROOT)}",
            ))
        except Exception as exc:
            errors[key] = f"{type(exc).__name__}: {exc}"
            checks.append(check(
                "report_" + key, False, errors[key]
            ))

    config_path = ROOT / "konfiguracia" / "vychodzie_hodnoty.toml"
    config = None
    try:
        config = tomllib.loads(config_path.read_text(encoding="utf-8"))
        checks.append(check("config_parse", True, "TOML sa načítal"))
    except Exception as exc:
        checks.append(check(
            "config_parse", False, f"{type(exc).__name__}: {exc}"
        ))

    if config is not None:
        security = config.get("bezpecnost", {})
        safe = (
            security.get("externe_modely") is False
            and security.get("hardverove_akcie") is False
            and security.get("vyzadovat_schvalenie_akcie") is True
        )
        checks.append(check(
            "security_defaults",
            safe,
            {
                "externe_modely": security.get("externe_modely"),
                "hardverove_akcie": security.get("hardverove_akcie"),
                "vyzadovat_schvalenie_akcie":
                    security.get("vyzadovat_schvalenie_akcie"),
            },
        ))

    gate = loaded.get("gate", {})
    gate_status = gate.get("status")
    gate_summary = gate.get("summary", {})
    gate_ok = (
        gate_status in ("PASS", "PASS_WITH_GAPS")
        and gate_summary.get("checks_failed") == 0
    )
    checks.append(check(
        "integration_gate",
        gate_ok,
        {
            "status": gate_status,
            "summary": gate_summary,
            "input_errors": gate.get("input_errors", []),
        },
    ))

    plan = loaded.get("plan", {})
    plan_summary = plan.get("summary", {})
    plan_modules = plan.get("modules", [])
    plan_ok = (
        plan.get("mode") == "PLAN_ONLY"
        and isinstance(plan_modules, list)
        and plan_summary.get("total") == len(plan_modules)
        and plan_summary.get("plan_eligible", -1)
            + plan_summary.get("blocked", -1)
            == plan_summary.get("total")
    )
    checks.append(check(
        "plan_consistency",
        plan_ok,
        {
            "mode": plan.get("mode"),
            "modules": len(plan_modules) if isinstance(plan_modules, list) else None,
            "summary": plan_summary,
        },
    ))

    cycle = loaded.get("cycle", {})
    security = cycle.get("security", {}) if isinstance(cycle.get("security"), dict) else {}
    explicit_execution_checks = []
    # Podpora oboch variant kľúčov (ASCII aj s diakritikou) podľa skutočného kontraktu
    for key in ("vykonavanie_akcii", "action_execution", "vykonávanie_akcií_povolené"):
        if key in cycle:
            explicit_execution_checks.append(cycle[key] is False)
        if key in security:
            explicit_execution_checks.append(security[key] is False)
    if "executed_actions" in cycle:
        explicit_execution_checks.append(cycle["executed_actions"] == 0)
    if "planned_tasks_executed" in cycle:
        explicit_execution_checks.append(cycle["planned_tasks_executed"] is False)

    cycle_ok = (
        cycle.get("status") == "PASS"
        and cycle.get("mode") == "READ_ONLY"
        and bool(explicit_execution_checks)
        and all(explicit_execution_checks)
    )
    action_fields = {}
    for k in ("vykonavanie_akcii", "action_execution", "vykonávanie_akcií_povolené", "executed_actions", "planned_tasks_executed", "mode"):
        if k in cycle:
            action_fields[k] = cycle[k]
    for k in ("vykonavanie_akcii", "action_execution", "vykonávanie_akcií_povolené"):
        if k in security:
            action_fields[f"security.{k}"] = security[k]
    checks.append(check(
        "decision_cycle",
        cycle_ok,
        {
            "status": cycle.get("status"),
            "mode": cycle.get("mode"),
            "explicit_execution_checks": explicit_execution_checks,
            "action_execution_fields": action_fields,
        },
    ))

    phase_report = loaded.get("phases", {})
    phase_summary = phase_report.get("summary", {})
    phases_ok = (
        phase_summary.get("phases_total") == 83
        and phase_summary.get("passed", 0)
            + phase_summary.get("blocked", 0)
            + phase_summary.get("not_verified", 0)
            == phase_summary.get("phases_total")
    )
    checks.append(check(
        "phase_evidence_consistency",
        phases_ok,
        {
            "overall": phase_report.get("overall"),
            "summary": phase_summary,
            "blockers": phase_report.get("current_blockers", []),
        },
    ))

    # Parse project Python files without executing their module bodies.
    python_files = []
    syntax_errors = []
    excluded_parts = {
        ".git", ".venv", "venv", "__pycache__", "site-packages"
    }
    for base in (ROOT / "jadro", ROOT / "bezpecnost",
                 ROOT / "nastroje", ROOT / "testy"):
        if not base.exists():
            continue
        for path in base.rglob("*.py"):
            if any(part in excluded_parts for part in path.parts):
                continue
            python_files.append(path)
            try:
                ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            except Exception as exc:
                syntax_errors.append({
                    "file": str(path.relative_to(ROOT)),
                    "error": f"{type(exc).__name__}: {exc}",
                })

    checks.append(check(
        "python_syntax",
        bool(python_files) and not syntax_errors,
        {
            "files_checked": len(python_files),
            "syntax_errors": syntax_errors[:30],
        },
    ))

    # Run tests and capture the real exit code and concise output.
    test_cmd = [sys.executable, "-m", "pytest", "-q"]
    try:
        proc = subprocess.run(
            test_cmd,
            cwd=ROOT,
            env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=300,
            check=False,
        )
        test_output = proc.stdout[-12000:]
        test_ok = proc.returncode == 0
        test_detail = {
            "command": test_cmd,
            "return_code": proc.returncode,
            "output_tail": test_output,
        }
    except Exception as exc:
        test_ok = False
        test_detail = {
            "command": test_cmd,
            "error": f"{type(exc).__name__}: {exc}",
        }

    checks.append(check("pytest_suite", test_ok, test_detail))

    ready_modules = [
        item.get("id") for item in plan_modules
        if isinstance(item, dict) and item.get("status") == "READY"
    ]
    not_ready_modules = [
        item.get("id") for item in plan_modules
        if isinstance(item, dict) and item.get("status") != "READY"
    ]

    failed_checks = [item for item in checks if item["status"] == "FAIL"]
    phase_gaps = phase_summary.get("not_verified", 83)
    gate_has_gaps = gate_status != "PASS"
    gaps_exist = bool(not_ready_modules) or phase_gaps > 0 or gate_has_gaps

    if failed_checks:
        overall = "BLOCKED"
    elif gaps_exist:
        overall = "PASS_WITH_GAPS"
    else:
        overall = "PASS"

    report = {
        "schema": "ela.zaverecny.audit.v1",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "project": "ELA-AV0.1",
        "overall": overall,
        "summary": {
            "checks_total": len(checks),
            "checks_passed": sum(x["status"] == "PASS" for x in checks),
            "checks_failed": len(failed_checks),
            "phase_18_100_not_verified": phase_gaps,
            "plan_ready_modules": ready_modules,
            "plan_not_ready_modules": not_ready_modules,
        },
        "checks": checks,
        "source_modules_modified": False,
        "external_models_called": False,
        "hardware_actions_executed": False,
        "deployments_performed": False,
        "data_deleted": False,
        "limitations": [
            "Audit potvrdzuje iba uvedené kontroly a dostupné dôkazy.",
            "PASS_WITH_GAPS neznamená dokončenie všetkých plánovaných funkcií.",
            "AST kontrola syntaxe nie je bezpečnostný audit ani dôkaz správnosti.",
            "Úspešné testy nepotvrdzujú automaticky všetky produkčné scenáre.",
        ],
    }

    DOCS.mkdir(parents=True, exist_ok=True)
    temp = OUT.with_suffix(".json.tmp")
    temp.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    os.replace(temp, OUT)

    print("=== ELA-AV0.1 | ZÁVEREČNÝ AUDIT ===")
    print("Celkový stav:", overall)
    print("Kontroly:", report["summary"]["checks_passed"], "/",
          report["summary"]["checks_total"])
    print("Zlyhané kontroly:", report["summary"]["checks_failed"])
    print("Neoverené etapy 18–100:", phase_gaps)
    print("READY moduly:", ", ".join(ready_modules) or "žiadne")
    print("Nepripravené moduly:", ", ".join(not_ready_modules) or "žiadne")

    for item in checks:
        print(f'{item["status"]}: {item["id"]}')

    print("Report: dokumentacia/zaverecny_audit.json")
    print("Existujúce zdrojové moduly: neupravené")
    return 0 if overall == "PASS" else 2 if overall == "PASS_WITH_GAPS" else 1

if __name__ == "__main__":
    raise SystemExit(run())
