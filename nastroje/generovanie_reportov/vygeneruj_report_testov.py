"""Generuje report testov výhradne zo skutočne vykonaného pytest behu."""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def spusti_pytest(pytest_args: list[str]) -> tuple[int, str]:
    cmd = [sys.executable, "-m", "pytest", *pytest_args]
    proc = subprocess.run(cmd, cwd=ROOT, text=True, capture_output=True)
    vystup = (proc.stdout or "") + ("\n" + proc.stderr if proc.stderr else "")
    # Ak -q skryje summary, doplníme bezpečné overenie počtu collected
    if not re.search(r"\d+\s+(passed|failed|errors?|skipped)", vystup):
        col = subprocess.run([sys.executable, "-m", "pytest", *pytest_args, "--collect-only", "-q"], cwd=ROOT, text=True, capture_output=True)
        col_out = (col.stdout or "") + ("\n" + col.stderr if col.stderr else "")
        vystup += "\n" + col_out
    return proc.returncode, vystup


def parsuj_suhrn(vystup: str, navratovy_kod: int | None = None) -> dict[str, int | str | None | bool]:
    riadky = [r.strip() for r in vystup.splitlines() if r.strip()]
    kandidati = [r for r in riadky if re.search(r"\b(passed|failed|error|errors|skipped|xfailed|xpassed|warning|warnings)\b", r, re.I)]
    suhrn = ""
    for r in reversed(kandidati):
        if re.search(r"\d+\s+(passed|failed|errors?|skipped|xfailed|xpassed|warnings?)\b", r, re.I):
            suhrn = r
            break
    if not suhrn and kandidati:
        suhrn = kandidati[-1]

    vys: dict[str, int | str | None | bool] = {
        "suhrn_riadok": suhrn,
        "collected": 0,
        "passed": 0,
        "failed": 0,
        "errors": 0,
        "skipped": 0,
        "xfailed": 0,
        "xpassed": 0,
        "warnings": 0,
        "cas_s": None,
        "summary_najdeny": bool(suhrn),
        "odvodene": False,
        "nekompletne": False,
    }

    for r in riadky:
        m = re.search(r"collected\s+(\d+)\s+items?", r, re.I)
        if m:
            vys["collected"] = int(m.group(1))
            break
    if not vys["collected"]:
        for r in reversed(riadky):
            m = re.search(r"(\d+)\s+tests?\s+collected", r, re.I)
            if m:
                vys["collected"] = int(m.group(1))
                break
    if not vys["collected"]:
        pocet = 0
        for r in riadky:
            m = re.search(r":\s*(\d+)\s*$", r)
            if m and ("/" in r or "\\" in r or r.startswith("testy") or ".py" in r):
                pocet += int(m.group(1))
        if pocet:
            vys["collected"] = pocet

    for key in ["passed", "failed", "errors", "skipped", "xfailed", "xpassed", "warnings"]:
        m = re.search(rf"(\d+)\s+{key}\b", suhrn, re.I)
        if m:
            vys[key] = int(m.group(1))
    mtime = re.search(r"in\s+([0-9.]+)s", suhrn)
    vys["cas_s"] = mtime.group(1) if mtime else None

    has_counts = any(int(vys[k]) > 0 for k in ["passed", "failed", "errors", "skipped", "xfailed", "xpassed"])
    if not has_counts and navratovy_kod == 0 and int(vys["collected"] or 0) > 0:
        # Fallback iba pre úspešný beh bez explicitného summary riadku.
        total = int(vys["collected"] or 0)
        accounted = int(vys["failed"]) + int(vys["errors"]) + int(vys["skipped"]) + int(vys["xfailed"])
        if accounted <= total:
            vys["passed"] = total - accounted
            vys["odvodene"] = True
            vys["suhrn_riadok"] = suhrn or f"{vys['passed']} passed (odvodene z collected={total}, exit_code=0)"
    elif not has_counts and navratovy_kod == 0:
        vys["nekompletne"] = True
        vys["suhrn_riadok"] = suhrn or "Neúplný pytest výstup pri exit_code=0; počty nie sú spoľahlivo parsovateľné."
    elif not has_counts and navratovy_kod not in (None, 0):
        vys["nekompletne"] = True
        vys["suhrn_riadok"] = suhrn or f"Neúplný pytest výstup pri exit_code={navratovy_kod}; počty nie sú spoľahlivo parsovateľné."
    elif navratovy_kod not in (None, 0) and int(vys["failed"]) == 0 and int(vys["errors"]) == 0:
        # Exit kód je autoritatívny: ak pytest zlyhal a nevieme naparsovať zlyhania, report je nekompletný.
        vys["nekompletne"] = True
        if not vys["suhrn_riadok"]:
            vys["suhrn_riadok"] = f"Neúplný pytest výstup pri exit_code={navratovy_kod}."
    return vys


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="reporty/vysledky_testov.json")
    parser.add_argument("--text-output", default="reporty/vysledky_testov.txt")
    parser.add_argument("pytest_args", nargs="*", default=["-q"])
    args = parser.parse_args()

    navratovy_kod, vystup = spusti_pytest(args.pytest_args)
    suhrn = parsuj_suhrn(vystup, navratovy_kod=navratovy_kod)
    report = {
        "typ": "realny_test_report",
        "vygenerovane": datetime.now(timezone.utc).isoformat(),
        "pracovny_adresar": str(ROOT),
        "prikaz": [sys.executable, "-m", "pytest", *args.pytest_args],
        "navratovy_kod": navratovy_kod,
        "suhrn": suhrn,
        "poznamka": "Report obsahuje iba výsledky z tohto behu. Exit kód pytestu je autoritatívny; ak je výstup neúplný/neparsovateľný, suhrn je označený ako nekompletný.",
    }

    out_json = ROOT / args.output
    out_txt = ROOT / args.text_output
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_txt.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    out_txt.write_text(
        "ELA AV0.1 - Realny report testov\n"
        f"Cas UTC: {report['vygenerovane']}\n"
        f"Prikaz: {' '.join(report['prikaz'])}\n"
        f"Navratovy kod: {navratovy_kod}\n"
        f"Suhrn: {suhrn['suhrn_riadok']}\n"
        f"Odvodene: {suhrn.get('odvodene')}\n"
        f"Nekompletne: {suhrn.get('nekompletne')}\n",
        encoding="utf-8",
    )
    print(out_txt)
    print(out_json)
    print(suhrn["suhrn_riadok"])
    return navratovy_kod


if __name__ == "__main__":
    raise SystemExit(main())
