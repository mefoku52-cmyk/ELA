"""Bezpečný plánovač: iba plánuje, nespúšťa plánované úlohy."""
from pathlib import Path
import json

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "dokumentacia" / "manifest_stav.json"
EVIDENCE = ROOT / "dokumentacia" / "overenie_modulov.json"

def planuj():
    if not MANIFEST.is_file() or not EVIDENCE.is_file():
        raise FileNotFoundError("Chýba manifest alebo dôkazový report.")

    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    evidence = json.loads(EVIDENCE.read_text(encoding="utf-8"))

    modules = manifest.get("modules", manifest.get("moduly"))
    if isinstance(modules, dict):
        modules = list(modules.values())
    if not isinstance(modules, list):
        raise ValueError("Nepodporovaný formát manifestu: zoznam modulov chýba.")

    evidence_items = evidence.get("module_results", {})
    rows = []
    for item in modules:
        if not isinstance(item, dict):
            continue
        mid = item.get("id", item.get("module_id", item.get("nazov")))
        if not mid:
            continue
        ev = evidence_items.get(mid, {})
        status = ev.get("status", "UNVERIFIED")
        rows.append({
            "id": mid,
            "status": status,
            "akcia": "POVOLENÉ_DO_PLÁNU" if status == "READY" else "BLOKOVANÉ",
            "dôvod": "Dôkazy READY" if status == "READY"
                     else "Modul nemá stav READY",
        })

    return {
        "schema": "ela.plan.uloh.v1",
        "mode": "PLAN_ONLY",
        "modules": rows,
        "summary": {
            "total": len(rows),
            "plan_eligible": sum(x["status"] == "READY" for x in rows),
            "blocked": sum(x["status"] != "READY" for x in rows),
        },
        "limitations": [
            "Plánovač nič nespúšťa ani nemení.",
            "Stav READY platí iba pre definované kontroly.",
            "Neznámy formát manifestu sa nesmie potichu interpretovať.",
        ],
    }

if __name__ == "__main__":
    result = planuj()
    out = ROOT / "dokumentacia" / "plan_uloh.json"
    tmp = out.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                   encoding="utf-8")
    tmp.replace(out)
    print(json.dumps(result["summary"], ensure_ascii=False))
    print("Report: dokumentacia/plan_uloh.json")
