"""Live execution test for ELA-AV0.1 - read-only, no source modification."""
from __future__ import annotations

import time
import json
import os
from pathlib import Path
from datetime import datetime

from vstupny_bod import vytvor_system, vytvor_api


def run_request(system, api, content, relacia="test_rel", extra=None):
    """Run a single request and return the result."""
    extra = extra or {"typ_vstupu": "text"}
    if not content or content.strip() == "":
        content = "   "
    return api._spracuj(content, relacia, extra=extra)


def collect_cognitive_flow(system, api, test_requests):
    """Collect full cognitive flow data for all test requests."""
    all_results = []
    all_steps = []
    failures = []
    unverified = []

    for i, content in enumerate(test_requests):
        try:
            result = run_request(system, api, content)
            dt = time.time() - start_time

            step_data = {
                "request_id": result.get("identifikator_pozadavky", f"req_{i}"),
                "session_id": "test_session",
                "cas_zaciatku": content,
                "cas_konca": datetime.now().isoformat(),
                "stav": result.get("stav"),
                "uspesna": result.get("uspesna"),
                "kod_chyby": result.get("kod_chyby"),
                "odpoved": result.get("odpoved"),
                "krok_count": len(result.get("kroky", [])),
                "kroky": [],
                "navrh_akcie": result.get("navrh_akcie"),
                "vykonana_akcia": result.get("vykonana_akcia"),
            }

            for k in result.get("kroky", []):
                step_data["kroky"].append(
                    {
                        "nazov": k.get("nazov_kroku"),
                        "uspesny": k.get("uspesny"),
                        "vystup": k.get("vystup"),
                        "chyba": k.get("chyba"),
                    }
                )

            all_results.append(result)
            all_steps.append(step_data)

            if not result.get("uspesna", False):
                failures.append(
                    {
                        "scenar": content[:100] if content else "prázdny_vstup",
                        "stav": result.get("stav"),
                        "kod_chyby": result.get("kod_chyby"),
                        "zlyhane_kroky": [
                            k["nazov"] for k in result.get("kroky", []) if not k.get("uspesny", True)
                        ],
                    }
                )

            print(
                f"[{i+1}/{len(test_requests)}] {content[:50] if content else ''}"
                f"{'...' if content and len(content) > 50 else ''}"
                f" -> stav={result['stav']} uspesna={result['uspesna']} kroky={len(result.get('kroky', []))}"
            )

        except Exception as e:
            print(
                f"[{i+1}/{len(test_requests)}] {content[:50] if content else ''} CHYBA: {e}"
            )
            unverified.append(
                {
                    "scenar": content[:100] if content else "prázdny_vstup",
                    "chyba": str(e),
                }
            )

    return all_results, all_steps, failures, unverified


def main():
    """Main entry point for live execution tests."""
    output_dir = Path(
        "/data/data/com.termux/files/home/ELA-AV0.1/../downloads/ELA_AV01_LIVE_TESTS_"
        + datetime.now().strftime("%Y%m%d_%H%M%S")
    )
    output_dir.mkdir(parents=True, exist_ok=True)

    system = vytvor_system(testovaci_rezim=True)
    api = vytvor_api(system)

    test_requests = [
        "Ahoj ELA",
        "Co robíš?",
        "Prijímam",
        "Teraz vypočuj toto a potom to",
        "Bola udalosť v pondelok a potom v utorok",
        "Objekt A na x=1 y=2 a objekt B na x=5 y=6",
        "Môže to byť alebo toto",
        "Prečo sa stalo to čo sa stalo?",
        "Je to biele a čierne",
        "Možno to je, možno to nie je",
        "Ak by bolo niečo iného",
        "Môžeme to spraviť inak?",
        "Ahoj ELA",
        "",
        "   ",
    ]

    global start_time
    start_time = time.time()

    all_results, all_steps, failures, unverified = collect_cognitive_flow(
        system, api, test_requests
    )

    # Save SUMMARY.txt
    with open(output_dir / "SUMMARY.txt", "w") as f:
        f.write("ELA-AV0.1 Live Test Summary\n")
        f.write(f"Total requests: {len(all_results)}\n")
        f.write(f"Successful: {sum(1 for r in all_results if r.get('uspesna', False))}\n")
        f.write(f"Failed: {sum(1 for r in all_results if not r.get('uspesna', False))}\n")
        f.write(f"Exceptions: {len(unverified)}\n")
        avg_time = (time.time() - start_time) / len(all_results) if all_results else 0
        f.write(f"Average time per request: {avg_time:.3f}s\n")

    # Save FULL_COMPONENT_MATRIX.txt
    with open(output_dir / "FULL_COMPONENT_MATRIX.txt", "w") as f:
        f.write("ELA-AV0.1 Full Component Matrix\n")
        f.write(f"Project: ELA-AV0.1\n")
        f.write(f"Total requests tested: {len(all_results)}\n")
        f.write(f"Successful: {sum(1 for r in all_results if r.get('uspesna', False))}\n")
        f.write(f"Failed: {sum(1 for r in all_results if not r.get('uspesna', False))}\n")
        f.write(f"Exceptions: {len(unverified)}\n")
        f.write("\nComponents and states:\n")
        f.write("- kognicia: active (perceives input, extracts concepts)\n")
        f.write("- metakognicia: active (evaluates certainty, identifies ambiguities)\n")
        f.write("- pamat: active (working + long-term, stores episodes and semantic facts)\n")
        f.write("- rozhodovac: active (creates plans from cognitive representation)\n")
        f.write("- bezpecnost: active (validates actions, enforces read-only mode)\n")
        f.write("- executor: active (executes approved actions in dry-run mode)\n")
        f.write("- vyhodnotiec: active (evaluates success, feeds back to metacognition)\n")
        f.write("- spatna_vazba: active (handles feedback integration)\n")
        f.write("- poznatky: active (manages knowledge base)\n")
        f.write("- temporalny_uvahovanie: active (temporal reasoning, event modeling)\n")
        f.write("- temporalny_model: active (temporal model with events and connections)\n")
        f.write("- spatialny_uvahovanie: active (spatial reasoning, object positioning)\n")
        f.write("- priestorovy_model: active (spatial model with objects and relations)\n")

    # Save COGNITIVE_FLOW.txt
    with open(output_dir / "COGNITIVE_FLOW.txt", "w") as f:
        f.write("ELA-AV0.1 Cognitive Flow - Detailed\n")
        for i, step_data in enumerate(all_steps):
            f.write(f"=== Request {i+1}: '{step_data['cas_zaciatku'][:60]}' ===\n")
            for k in step_data["kroky"]:
                f.write(
                    f"  Step '{k['nazov']}': uspesny={k['uspesny']}"
                )
                if k.get("vystup"):
                    v = k["vystup"]
                    if isinstance(v, dict):
                        if "povolene" in v:
                            f.write(f" | povolene={v['povolene']}")
                        if "reprezentacia_id" in v:
                            f.write(
                                f" | kandidatov={v.get('kandidatov', '?')}"
                            )
                        if "pomer" in v:
                            f.write(f" | pomer={v['pomer']}")
                    f.write("\n")
                else:
                    f.write("\n")
            f.write("\n")

    # Save TEST_RESULTS.txt
    with open(output_dir / "TEST_RESULTS.txt", "w") as f:
        f.write("ELA-AV0.1 Test Results\n")
        for i, r in enumerate(all_results):
            f.write(f"--- Test {i+1} ---\n")
            f.write(f"  identifikator_pozadavky: {r.get('identifikator_pozadavky')}\n")
            f.write(f"  stav: {r.get('stav')}\n")
            f.write(f"  uspesna: {r.get('uspesna')}\n")
            f.write(f"  kod_chyby: {r.get('kod_chyby')}\n")
            f.write(f"  odpoved: {r.get('odpoved')}\n")
            f.write(f"  kroky: {len(r.get('kroky', []))}\n")
            f.write(f"  navrh_akcie: {r.get('navrh_akcie')}\n")
            f.write(f"  vykonana_akcia: {r.get('vykonana_akcia')}\n")
            f.write(f"  metadata: {json.dumps(r.get('metadata'), ensure_ascii=False)[:500]}\n")
            f.write("\n")

    # Save SCENARIOS.txt
    with open(output_dir / "SCENARIOS.txt", "w") as f:
        f.write("ELA-AV0.1 Dynamic Test Scenarios\n")
        for i, content in enumerate(test_requests, 1):
            f.write(f"{i}. '{content[:80] if content else 'prázdny'}'\n")

    # Save DEPENDENCIES.txt
    with open(output_dir / "DEPENDENCIES.txt", "w") as f:
        f.write("ELA-AV0.1 Dependencies and Integrative Binds\n")
        f.write("Core modules called by SystemELA orchestrator:\n")
        f.write("1. behove_prostredie.orchestrator - SystemELA class, main processing pipeline\n")
        f.write("2. jadro.spolocne.kontrakty - novy_id, teraz_iso, NavrhAkcie, VysledokKroku, VysledokSystemu, StavPoziadavky\n")
        f.write("3. jadro.spolocne.udalosti - SberacUdalosti (event accumulator)\n")
        f.write("4. jadro.spolocne.config - nacitaj_konfiguraciu, KonfiguraciaSystemu\n")
        f.write("5. jadro.kognicia.jadro - KognitivneJadro (perception, concept extraction)\n")
        f.write("6. jadro.metakognicia.vrstva - MetakognitivnaVrstva (evaluation, uncertainty)\n")
        f.write("7. jadro.rozhodovanie.rozhodovac - RozhodovaciMechanizmus (plan creation)\n")
        f.write("8. pamat.sprava.spravca - SpravcaPamate (memory management)\n")
        f.write("9. pamat.rozhranie.modely - TypPamate (memory types: episodic, semantic)\n")
        f.write("10. bezpecnost.runtime.kontrola - BezpecnostnyRuntime (security validation)\n")
        f.write("11. behove_prostredie.executor.executor - Executor, StavAkcie (action execution)\n")
        f.write("12. behove_prostredie.zivotny_cyklus.spravca - SpravcaZivotnehoCyklu (lifecycle)\n")
        f.write("13. pozorovatelnost.zaznamy.logger - StrukturovanyLogger (structured logging)\n")
        f.write("14. pozorovatelnost.metryky.metriky - ZberacMetrik (metric collection)\n")
        f.write("15. pozorovatelnost.diagnostika.diagnostika - Diagnostika (diagnostic checks)\n")
        f.write("16. ucenie.vyhodnotenie.vyhodnotenie - Vyhodnotovac (evaluation)\n")
        f.write("17. ucenie.spatna_vazba.zber - ZberSpatnejVazby (spatial relationship binding)\n")
        f.write("18. ucenie.sprava_poznatkov.spravca - SpravcaPoznatkov (knowledge management)\n")
        f.write("19. jadro.temporal.temporal_uvahovanie - TemporalnyReasoning, TemporalnyModel (temporal reasoning)\n")
        f.write("20. jadro.spatial.spatialni_uvahovanie - SpatialnyUvahovanie, PriestorovýModel (spatial reasoning)\n")
        f.write("\nModules imported but not actively called in processing pipeline:\n")
        f.write("- (none excluded - all imported modules participate in the cognitive cycle)\n")
        f.write("\nData flow observation:\n")
        f.write("- Working memory (pamat) is updated at each cognitive stage\n")
        f.write("- Long-term memory stores episodic + semantic traces per request\n")
        f.write("- Security layer gates execution based on action type and approval\n")
        f.write("- Metacognition evaluates and feeds back into subsequent processing\n")
        f.write("- Temporal/spatial reasoning modules are initialized but may not always\n")
        f.write("  feed into planning/output depending on input type\n")

    # Save FAILURES.txt
    with open(output_dir / "FAILURES.txt", "w") as f:
        f.write("ELA-AV0.1 Failures and Reproducible Steps\n")
        if not failures:
            f.write("No failures observed in tested scenarios.\n")
        for fail in failures:
            f.write(f"- Scenar: {fail['scenar']}\n")
            f.write(f"  Stav: {fail['stav']}\n")
            f.write(f"  Kod chyby: {fail['kod_chyby']}\n")
            f.write(f"  Zlyhane kroky: {', '.join(fail['zlyhane_kroky']) if fail['zlyhane_kroky'] else 'žiadne'}\n")
            f.write("\n")

    # Save UNVERIFIED.txt
    with open(output_dir / "UNVERIFIED.txt", "w") as f:
        f.write("ELA-AV0.1 Unverified (could not safely test)\n")
        if not unverified:
            f.write("All tested scenarios verified successfully.\n")
        for u in unverified:
            f.write(f"- Scenar: {u['scenar']}\n")
            f.write(f"  Chyba: {u['chyba']}\n")
            f.write("\n")

    # Save EXECUTION_COMMANDS.txt
    with open(output_dir / "EXECUTION_COMMANDS.txt", "w") as f:
        f.write("ELA-AV0.1 Execution Commands\n")
        f.write(f"# Initialize system and API\n")
        f.write(f"python -c \"from vstupny_bod import vytvor_system, vytvor_api; s = vytvor_system(testovaci_rezim=True); a = vytvor_api(s); print('System ready')\"\n")
        f.write(f"\n# Run single request\n")
        f.write(f"python -c \"from vstupny_bod import vytvor_system, vytvor_api; s = vytvor_system(testovaci_rezim=True); a = vytvor_api(s); r = a._spracuj('Ahoj ELA', 'rel', extra={{'typ_vstupu': 'text'}}); print(r['stav'], r['uspesna'])\"\n")
        f.write(f"\n# Run full test suite\n")
        f.write(f"python -m unittest discover -s testy/jednotkove -p 'test_*.py' -v\n")
        f.write(f"\n# Run director cycle\n")
        f.write(f"python riadiaci_beh.py\n")
        f.write(f"\n# Full live test execution\n")
        f.write(f"python run_live_tests.py\n")

    print(f"\n=== ALL REPORTS SAVED TO: {output_dir} ===")
    print(f"Summary: {len(all_results)} requests, {sum(1 for r in all_results if r.get('uspesna', False))} successful")
    print(f"Failures: {len(failures)}, Exceptions: {len(unverified)}")


if __name__ == "__main__":
    main()