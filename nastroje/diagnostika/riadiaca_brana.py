"""Desaťbodová integračná brána ELA-AV0.1.
Iba číta vstupy a vytvára vlastný report. Nevykonáva akcie.
"""
from pathlib import Path
import json
import os
import tomllib
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[2]
REPORT = ROOT / "dokumentacia" / "brana_integrity.json"

def nacitaj_json(cesta):
    with cesta.open("r", encoding="utf-8") as subor:
        return json.load(subor)

def vyhodnot(vstupy):
    kontroly = []

    def zaznamenaj(cislo, nazov, ok, detail):
        kontroly.append({
            "krok": cislo,
            "nazov": nazov,
            "stav": "PASS" if ok else "FAIL",
            "detail": str(detail),
        })

    # 1. Vstupy sú dostupné a majú správny základný typ.
    povinne = ("manifest", "evidence", "plan", "cycle", "config")
    chybajuce = [k for k in povinne if k not in vstupy]
    zaznamenaj(1, "úplnosť vstupov", not chybajuce,
               "chýbajú: " + ", ".join(chybajuce) if chybajuce else "všetky vstupy načítané")

    # 2. Manifest je platný JSON objekt.
    zaznamenaj(2, "manifest", isinstance(vstupy.get("manifest"), dict),
               "JSON objekt")

    # 3. Dôkazový report má očakávané polia.
    ev = vstupy.get("evidence", {})
    ev_valid = (
        isinstance(ev, dict)
        and isinstance(ev.get("module_results"), dict)
        and isinstance(ev.get("summary"), dict)
        and isinstance(ev.get("syntax"), dict)
        and isinstance(ev.get("full_test_suite"), dict)
    )
    zaznamenaj(3, "štruktúra dôkazov", ev_valid,
               "module_results, summary, syntax, full_test_suite")

    # 4. Syntax a predchádzajúca úplná sada testov.
    testy_ok = (
        ev.get("syntax", {}).get("status") == "PASS"
        and ev.get("full_test_suite", {}).get("status") == "PASS"
    )
    zaznamenaj(4, "predchádzajúce overenie", testy_ok,
               "syntax a celá sada testov musia byť PASS")

    # 5. Počet READY sa musí zhodovať so skutočnými stavmi modulov.
    moduly = ev.get("module_results", {})
    real_ready = sum(
        isinstance(x, dict) and x.get("status") == "READY"
        for x in moduly.values()
    )
    uvedene_ready = ev.get("summary", {}).get("ready")
    ready_ok = isinstance(uvedene_ready, int) and uvedene_ready == real_ready
    zaznamenaj(5, "konzistencia READY", ready_ok,
               f"report={uvedene_ready}, vypočítané={real_ready}")

    # 6. Zlyhané moduly nesmú byť skryté v súhrne.
    zlyhane = [
        mid for mid, item in moduly.items()
        if isinstance(item, dict) and item.get("status") in {
            "MISSING", "SYNTAX_ERROR", "TEST_FAILED", "SMOKE_FAILED"
        }
    ]
    fail_count = ev.get("summary", {}).get("failed")
    fail_ok = isinstance(fail_count, int) and fail_count == len(zlyhane) and not zlyhane
    zaznamenaj(6, "zlyhania modulov", fail_ok,
               f"počet v reporte={fail_count}, nájdené={len(zlyhane)}")

    # 7. Plán úloh musí byť konzistentný a výhradne plánovací.
    plan = vstupy.get("plan", {})
    ps = plan.get("summary", {}) if isinstance(plan, dict) else {}
    plan_ok = (
        isinstance(plan, dict)
        and plan.get("mode") == "PLAN_ONLY"
        and isinstance(plan.get("modules"), list)
        and ps.get("total") == len(plan.get("modules", []))
        and ps.get("plan_eligible", 0) + ps.get("blocked", 0) == ps.get("total")
    )
    zaznamenaj(7, "plán úloh", plan_ok,
               "PLAN_ONLY a konzistentné počty")

    # 8. Rozhodovací cyklus musí byť v režime iba čítania.
    cycle = vstupy.get("cycle", {})
    sec = cycle.get("security", {}) if isinstance(cycle, dict) else {}
    cycle_ok = (
        isinstance(cycle, dict)
        and cycle.get("mode") == "READ_ONLY"
        and sec.get("vykonávanie_akcií_povolené") is False
    )
    zaznamenaj(8, "rozhodovací cyklus", cycle_ok,
               "READ_ONLY a vykonávanie akcií vypnuté")

    # 9. Bezpečnostná konfigurácia musí mať konzervatívne nastavenia.
    config = vstupy.get("config", {})
    security = config.get("bezpecnost", {}) if isinstance(config, dict) else {}
    security_ok = (
        security.get("externe_modely") is False
        and security.get("hardverove_akcie") is False
        and security.get("vyzadovat_schvalenie_akcie") is True
    )
    zaznamenaj(9, "bezpečnostná konfigurácia", security_ok,
               "externé modely OFF, hardvér OFF, schvaľovanie ON")

    # 10. Neoverené moduly sa nesmú označiť za pripravené.
    unverified = [
        mid for mid, item in moduly.items()
        if isinstance(item, dict) and item.get("status") != "READY"
    ]
    all_pass = all(c["stav"] == "PASS" for c in kontroly)
    status = "PASS" if all_pass and not unverified else (
        "PASS_WITH_GAPS" if all_pass else "BLOCKED"
    )
    zaznamenaj(10, "klasifikácia pripravenosti",
               status != "BLOCKED",
               f"stav={status}; neREADY moduly={unverified}")

    # Výsledný stav sa počíta znova vrátane desiatej kontroly.
    if any(c["stav"] == "FAIL" for c in kontroly):
        status = "BLOCKED"
    elif unverified:
        status = "PASS_WITH_GAPS"
    else:
        status = "PASS"

    return {
        "schema": "ela.integracna.brana.v1",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "status": status,
        "mode": "READ_ONLY",
        "checks": kontroly,
        "summary": {
            "checks_total": len(kontroly),
            "checks_passed": sum(c["stav"] == "PASS" for c in kontroly),
            "checks_failed": sum(c["stav"] == "FAIL" for c in kontroly),
            "ready_modules": real_ready,
            "not_ready_modules": unverified,
        },
        "safety": {
            "source_files_modified": False,
            "external_models_called": False,
            "hardware_actions_executed": False,
            "planned_tasks_executed": False,
        },
        "limitations": [
            "Kontrola potvrdzuje iba definované vlastnosti a dostupné reporty.",
            "READY nie je dôkaz produkčnej úplnosti ani absolútnej bezpečnosti.",
            "PASS_WITH_GAPS znamená, že existujú neoverené alebo nepripravené moduly.",
        ],
    }

def spusti():
    cesty = {
        "manifest": ROOT / "dokumentacia" / "manifest_stav.json",
        "evidence": ROOT / "dokumentacia" / "overenie_modulov.json",
        "plan": ROOT / "dokumentacia" / "plan_uloh.json",
        "cycle": ROOT / "dokumentacia" / "rozhodovaci_cyklus.json",
        "config": ROOT / "konfiguracia" / "vychodzie_hodnoty.toml",
    }
    vstupy = {}
    chyby = []
    for nazov, cesta in cesty.items():
        try:
            if nazov == "config":
                with cesta.open("rb") as f:
                    vstupy[nazov] = tomllib.load(f)
            else:
                vstupy[nazov] = nacitaj_json(cesta)
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            chyby.append(f"{nazov}: {type(exc).__name__}: {exc}")

    if chyby:
        vysledok = {
            "schema": "ela.integracna.brana.v1",
            "status": "BLOCKED",
            "mode": "READ_ONLY",
            "input_errors": chyby,
            "safety": {
                "source_files_modified": False,
                "external_models_called": False,
                "hardware_actions_executed": False,
                "planned_tasks_executed": False,
            },
        }
    else:
        vysledok = vyhodnot(vstupy)

    REPORT.parent.mkdir(parents=True, exist_ok=True)
    tmp = REPORT.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(vysledok, ensure_ascii=False, indent=2) + "\n",
                   encoding="utf-8")
    os.replace(tmp, REPORT)

    print("=== ELA-AV0.1 | INTEGRAČNÁ BRÁNA ===")
    print("Stav:", vysledok["status"])
    for item in vysledok.get("checks", []):
        print(f'{item["krok"]:02d}. {item["nazov"]}: {item["stav"]}')
    print("Report: dokumentacia/brana_integrity.json")
    print("Zdrojové moduly: neupravené")
    return 0 if vysledok["status"] in {"PASS", "PASS_WITH_GAPS"} else 1

if __name__ == "__main__":
    raise SystemExit(spusti())
