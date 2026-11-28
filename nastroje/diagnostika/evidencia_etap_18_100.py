"""Evidencia etáp 18–100 pre ELA-AV0.1.

Read-only voči zdrojovým modulom.
Vytvára iba vlastný report a nikdy neoznačí chýbajúci dôkaz za úspech.
"""
from pathlib import Path
from datetime import datetime, timezone
import json
import ast
import tomllib
import os

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "dokumentacia" / "evidencia_etap_18_100.json"

ARTIFACTS = {
    "manifest": "dokumentacia/manifest_stav.json",
    "evidence": "dokumentacia/overenie_modulov.json",
    "plan": "dokumentacia/plan_uloh.json",
    "cycle": "dokumentacia/rozhodovaci_cyklus.json",
    "gate": "dokumentacia/brana_integrity.json",
    "config": "konfiguracia/vychodzie_hodnoty.toml",
}

STAGES = [
    (18, "Diagnostika integračnej brány", "Kontrola dôvodov BLOCKED v aktuálnom reporte."),
    (19, "Opakovateľnosť testov", "Overiť stabilné výsledky pri opakovanom spustení."),
    (20, "Bezpečnostné invarianty", "Potvrdiť, že akcie ostávajú vypnuté."),
    (21, "Konzistencia manifestu", "Porovnať deklarované moduly so skutočnými súbormi."),
    (22, "Úplnosť dôkazov", "Prepojiť každý stav READY s konkrétnym dôkazom."),
    (23, "Kontrola závislostí", "Overiť neznáme závislosti a cykly."),
    (24, "Validácia identifikátorov", "Odmietnuť duplicitné identifikátory."),
    (25, "Validácia schémy reportov", "Definovať a kontrolovať verzie schém."),
    (26, "Politika čítania", "Overiť prednosť režimu iba čítania."),
    (27, "Schvaľovanie zápisov", "Zápisy vyžadujú explicitné schválenie."),
    (28, "Odmietnutie neznámych akcií", "Neznáme akcie musia byť odmietnuté."),
    (29, "Audit rozhodnutí", "Zaznamenávať dôvody povolenia a odmietnutia."),
    (30, "Minimalizácia oprávnení", "Oddeliť diagnostiku od vykonávania."),
    (31, "Ochrana tajomstiev", "Testovať redakciu tokenov a citlivých hodnôt."),
    (32, "Kontrola konfigurácie", "Overiť predvolené bezpečnostné hodnoty."),
    (33, "Ochrana proti neplatným vstupom", "Odmietať poškodené a neúplné vstupy."),
    (34, "Bezpečná práca so súbormi", "Kontrolovať cesty a povolené výstupy."),
    (35, "Integrita reportov", "Overiť konzistentné a atomické zápisy reportov."),
    (36, "Plánovanie úloh", "Overiť tvorbu plánu bez vykonania úloh."),
    (37, "Poradie úloh", "Dodržať topologické poradie závislostí."),
    (38, "Blokované úlohy", "Blokovať úlohy bez splnených predpokladov."),
    (39, "Rozpoznanie cyklov", "Odmietnuť cyklické závislosti."),
    (40, "Prioritizácia", "Definovať reprodukovateľné pravidlá priorít."),
    (41, "Správa neúspešných úloh", "Zaznamenať chybu bez automatickej opravy."),
    (42, "Opakovanie úloh", "Definovať bezpečné pravidlá opakovania."),
    (43, "Časové limity", "Definovať limity pre dlhé úlohy."),
    (44, "Zrušenie úlohy", "Bezpečne ukončiť prerušenú úlohu."),
    (45, "Súhrn plánu", "Porovnať plán s výsledkami vykonania, ak existujú."),
    (46, "Štruktúra pamäte", "Definovať typy a vlastníctvo uložených údajov."),
    (47, "Pôvod údajov", "Zaznamenať zdroj každého uloženého faktu."),
    (48, "Časová platnosť", "Rozlíšiť aktuálne a zastarané údaje."),
    (49, "Konzistencia pamäte", "Detegovať rozporné záznamy."),
    (50, "Mazanie údajov", "Definovať riadené mazanie až po schválení."),
    (51, "Ochrana súkromia", "Minimalizovať osobné a citlivé údaje."),
    (52, "Audit pamäte", "Zaznamenávať zmeny bez úniku tajomstiev."),
    (53, "Obnova stavu", "Definovať bezpečnú obnovu z overených údajov."),
    (54, "Verzovanie schém", "Zabezpečiť kompatibilitu medzi verziami."),
    (55, "Retencia údajov", "Definovať lehoty uchovávania."),
    (56, "Rozhrania adaptérov", "Definovať kontrakty pre externé adaptéry."),
    (57, "Izolácia adaptérov", "Oddeliť chyby adaptérov od jadra."),
    (58, "Časové limity adaptérov", "Zabrániť neobmedzenému čakaniu."),
    (59, "Validácia odpovedí", "Overovať typ a štruktúru výsledkov."),
    (60, "Opakovateľné adaptéry", "Testovať deterministické správanie."),
    (61, "Rozhranie API", "Definovať explicitné vstupné kontrakty."),
    (62, "Autorizácia API", "Overiť oprávnenia pred citlivými operáciami."),
    (63, "Validácia požiadaviek", "Odmietať neplatné a nadmerné vstupy."),
    (64, "Obmedzenie požiadaviek", "Definovať limity frekvencie a veľkosti."),
    (65, "Záznamy API", "Zaznamenávať udalosti bez citlivých hodnôt."),
    (66, "Kognitívne moduly", "Definovať hranice medzi plánovaním a inferenciou."),
    (67, "Neistota", "Odlišovať overené fakty od hypotéz."),
    (68, "Zdôvodnenie rozhodnutí", "Ukladať stručné, kontrolovateľné dôvody."),
    (69, "Konfliktné ciele", "Definovať pravidlá riešenia konfliktov."),
    (70, "Hodnotenie výsledkov", "Porovnávať výsledok s očakávaným kontraktom."),
    (71, "Detekcia odchýlok", "Rozpoznať rozdiel medzi očakávaným a skutočným stavom."),
    (72, "Ochrana pred cyklom", "Zastaviť opakované neproduktívne plánovanie."),
    (73, "Ľudské schválenie", "Vyžadovať schválenie rizikových operácií."),
    (74, "Vysvetliteľné blokovanie", "Uviesť dôvod každého blokovania."),
    (75, "Kognitívne regresné testy", "Testovať predchádzajúce známe zlyhania."),
    (76, "Integračný kontrakt", "Definovať spoločný kontrakt komponentov."),
    (77, "Chybové hranice", "Izolovať chyby medzi komponentmi."),
    (78, "Čiastočné zlyhanie", "Bezpečne spracovať nedostupný komponent."),
    (79, "Korelácia behov", "Priradiť reporty ku konkrétnemu behu."),
    (80, "Detekcia zastaraných reportov", "Nepoužiť neaktuálny dôkaz ako aktuálny."),
    (81, "Deterministický výstup", "Obmedziť náhodné rozdiely v reportoch."),
    (82, "Testovacie pokrytie", "Zmapovať kontrakty na testy."),
    (83, "Testy odolnosti", "Testovať chybné, prázdne a poškodené vstupy."),
    (84, "Testy regresie", "Zachovať testy už opravených chýb."),
    (85, "Testy celého cyklu", "Overiť celý tok od vstupu po report."),
    (86, "Reprodukovateľné prostredie", "Zdokumentovať verzie a závislosti."),
    (87, "Kontrola závislostí balíkov", "Vyhodnotiť riziká knižníc."),
    (88, "Kontrola tajomstiev v repozitári", "Hľadať možné úniky bez vypisovania hodnôt."),
    (89, "Kontrola ciest", "Zabrániť neautorizovanému zápisu mimo projektu."),
    (90, "Kontrola oprávnení", "Minimalizovať prístupové práva."),
    (91, "Obnova po zlyhaní", "Zdokumentovať bezpečné zotavenie."),
    (92, "Prevádzkové monitorovanie", "Definovať merateľné signály zdravia."),
    (93, "Prevádzkové limity", "Definovať limity CPU, pamäte a času."),
    (94, "Postup nasadenia", "Vyžadovať samostatné schválenie nasadenia."),
    (95, "Návrat po nasadení", "Definovať a testovať rollback."),
    (96, "Akceptačné kritériá", "Definovať merateľné podmienky dokončenia."),
    (97, "Bezpečnostná revízia", "Vyžadovať kontrolu rizík pred produkciou."),
    (98, "Integračná akceptácia", "Overiť všetky povinné kontrakty."),
    (99, "Nezávislé overenie", "Oddeliť výsledok testov od tvrdenia autora."),
    (100, "Záverečné rozhodnutie", "Vydať PASS iba pri splnení všetkých povinných kritérií."),
]

def nacitaj_json(rel):
    path = ROOT / rel
    if not path.is_file():
        raise FileNotFoundError(rel)
    with path.open(encoding="utf-8") as f:
        value = json.load(f)
    if not isinstance(value, dict):
        raise ValueError(f"{rel}: očakával sa JSON objekt")
    return value

def diagnostika_brany():
    path = ROOT / ARTIFACTS["gate"]
    if not path.is_file():
        return ["Chýba dokumentacia/brana_integrity.json"]
    try:
        data = nacitaj_json(ARTIFACTS["gate"])
    except (OSError, ValueError) as exc:
        return [f"Report brány sa nedá načítať: {type(exc).__name__}"]
    reasons = []
    if data.get("status") == "BLOCKED":
        for check in data.get("checks", []):
            if isinstance(check, dict) and check.get("stav") == "FAIL":
                reasons.append(
                    f'{check.get("krok", "?")}. {check.get("nazov", "neznáma kontrola")}: '
                    f'{check.get("detail", "bez detailu")}'
                )
        for error in data.get("input_errors", []):
            reasons.append(str(error))
        if not reasons:
            reasons.append("Report uvádza BLOCKED, ale neobsahuje konkrétne dôvody.")
    elif data.get("status") not in {"PASS", "PASS_WITH_GAPS"}:
        reasons.append(f'Neznámy stav brány: {data.get("status")!r}')
    return reasons

def vykonaj():
    reasons = diagnostika_brany()
    artifact_status = {}
    for key, rel in ARTIFACTS.items():
        artifact_status[key] = {
            "path": rel,
            "exists": (ROOT / rel).is_file(),
        }

    stages = []
    for number, name, criterion in STAGES:
        if number == 18:
            passed = not reasons
            stages.append({
                "phase": number,
                "name": name,
                "criterion": criterion,
                "status": "PASS" if passed else "BLOCKED",
                "evidence": reasons if reasons else ["Report brány neuvádza BLOCKED."],
            })
        else:
            stages.append({
                "phase": number,
                "name": name,
                "criterion": criterion,
                "status": "NOT_VERIFIED",
                "evidence": [],
                "note": "Vyžaduje samostatnú implementáciu alebo konkrétny testovací dôkaz.",
            })

    # Neoznačovať budúce etapy ako hotové na základe existencie súborov.
    summary = {
        "phases_total": len(stages),
        "phase_range": "18-100",
        "passed": sum(x["status"] == "PASS" for x in stages),
        "blocked": sum(x["status"] == "BLOCKED" for x in stages),
        "not_verified": sum(x["status"] == "NOT_VERIFIED" for x in stages),
        "artifacts_present": sum(x["exists"] for x in artifact_status.values()),
        "artifacts_total": len(artifact_status),
    }
    overall = "BLOCKED" if summary["blocked"] else "INCOMPLETE"

    return {
        "schema": "ela.etapy.18-100.v1",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "overall": overall,
        "mode": "READ_ONLY",
        "summary": summary,
        "artifacts": artifact_status,
        "current_blockers": reasons,
        "phases": stages,
        "safety": {
            "existing_source_modules_modified": False,
            "external_models_called": False,
            "hardware_actions_executed": False,
            "deployments_performed": False,
            "data_deleted": False,
        },
        "interpretation": [
            "Tento report je evidencia etáp, nie tvrdenie, že všetkých 83 etáp je implementovaných.",
            "Etapa dostane PASS až po definovanom overení.",
            "NOT_VERIFIED neznamená úspech ani zlyhanie; znamená chýbajúci dôkaz.",
            "Žiadny produkčný ani hardvérový úkon sa nevykonáva.",
        ],
    }

def main():
    report = vykonaj()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    temp = OUT.with_suffix(".json.tmp")
    temp.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8")
    os.replace(temp, OUT)

    print("=== ELA-AV0.1 | ETAPY 18–100 ===")
    print("Celkový stav:", report["overall"])
    print("Etáp:", report["summary"]["phases_total"])
    print("PASS:", report["summary"]["passed"])
    print("BLOCKED:", report["summary"]["blocked"])
    print("NOT_VERIFIED:", report["summary"]["not_verified"])
    print("Dostupné artefakty:",
          report["summary"]["artifacts_present"], "/",
          report["summary"]["artifacts_total"])
    if report["current_blockers"]:
        print()
        print("=== AKTUÁLNE BLOKÁTORY ===")
        for reason in report["current_blockers"]:
            print("-", reason)
    print()
    print("Report: dokumentacia/evidencia_etap_18_100.json")
    print("Existujúce zdrojové moduly: nezmenené")
    return 0 if report["overall"] == "INCOMPLETE" else 1

if __name__ == "__main__":
    raise SystemExit(main())
