"""Integrovaný read-only cyklus s explicitným bezpečnostným rozhodnutím."""
from pathlib import Path
import json
from nastroje.diagnostika.planovac_uloh import planuj

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "konfiguracia" / "vychodzie_hodnoty.toml"

def vyhodnot():
    import tomllib
    if not CONFIG.is_file():
        raise FileNotFoundError("Chýba bezpečnostná konfigurácia.")
    cfg = tomllib.loads(CONFIG.read_text(encoding="utf-8"))
    security = cfg.get("bezpecnost", {})

    plan = planuj()
    externe = security.get("externe_modely", True)
    hardware = security.get("hardverove_akcie", True)
    approval = security.get("vyzadovat_schvalenie_akcie", False)

    # Konzervatívne pravidlo: tento cyklus povoľuje iba plánovanie.
    return {
        "schema": "ela.rozhodovaci.cyk lus.v1".replace(" ", ""),
        "mode": "READ_ONLY",
        "plan": plan["summary"],
        "security": {
            "externe_modely": externe,
            "hardverove_akcie": hardware,
            "vyzadovat_schvalenie_akcie": approval,
            "plánovanie_povolené": True,
            "vykonávanie_akcií_povolené": False,
        },
        "status": "PASS" if not externe and not hardware and approval else "BLOCKED",
        "limitations": [
            "Nevykonáva naplánované úlohy.",
            "Nevolá externé modely.",
            "Nespúšťa hardvérové akcie.",
            "Nemení zdrojové moduly.",
        ],
    }

if __name__ == "__main__":
    result = vyhodnot()
    out = ROOT / "dokumentacia" / "rozhodovaci_cyklus.json"
    tmp = out.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                   encoding="utf-8")
    tmp.replace(out)
    print("Stav cyklu:", result["status"])
    print("Plán:", result["plan"])
    print("Vykonávanie akcií:", result["security"]["vykonávanie_akcií_povolené"])
    print("Report: dokumentacia/rozhodovaci_cyklus.json")
