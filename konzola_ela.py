#!/usr/bin/env python3
import json
import sys
import traceback

from behove_prostredie.orchestrator import SystemELA

RELACIA = "moja_konzolova_relacia"


def zobraz(hodnota):
    try:
        return json.dumps(hodnota, ensure_ascii=False, indent=2, default=str)
    except Exception:
        return str(hodnota)


def hlavicka(text):
    print("\n" + "=" * 65)
    print(text)
    print("=" * 65)


def zobraz_vysledok(v):
    hlavicka("PRIEBEH SPRACOVANIA ELA")

    print(f"Stav: {getattr(v, 'stav', 'neznámy')}")
    print(f"Úspešná požiadavka: {getattr(v, 'uspesna', 'neznáme')}")
    print(f"ID požiadavky: {getattr(v, 'identifikator_pozadavky', 'neznáme')}")

    kroky = getattr(v, "kroky", []) or []

    if not kroky:
        print("\nELA nevrátila žiadne zaznamenané kroky.")
    else:
        for i, krok in enumerate(kroky, 1):
            nazov = getattr(krok, "nazov_kroku", "neznámy krok")
            uspesny = getattr(krok, "uspesny", None)
            vystup = getattr(krok, "vystup", None)
            chyba = getattr(krok, "chyba", None)

            print(f"\n[{i}] {nazov}")
            print(f"    Výsledok: {'OK' if uspesny else 'CHYBA'}")

            if vystup is not None:
                print("    Výstup:")
                print(zobraz(vystup))

            if chyba:
                print(f"    Chyba: {chyba}")

    hlavicka("ODPOVEĎ ELA")
    # Privolené AIChat prezentovanie podľa konfigurácie
    ai_vystup = getattr(v, "metadata", {}).get("ai_vystup")
    odpoved = getattr(v, "odpoved", "")
    if ai_vystup is not None and ai_vystup.strip():
        print(ai_vystup)
    else:
        print(odpoved)

    hlavicka("ĎALŠIE INFORMÁCIE")
    print("Vykonaná akcia:", getattr(v, "vykonana_akcia", False))
    print("Kód chyby:", getattr(v, "kod_chyby", None))
    print(zobraz(getattr(v, "metadata", {})))


def main():
    print("\nELA-AV0.1 | INTERAKTÍVNA KONZOLA")
    print("Inicializujem skutočné kognitívne jadro...")

    try:
        ela = SystemELA(testovaci_rezim=False)
    except Exception as e:
        print(f"\nELA sa nepodarilo spustiť: {type(e).__name__}: {e}")
        traceback.print_exc()
        return 1

    print("ELA je inicializovaná.")
    print("Príkazy: stav | pomoc | koniec")
    print("\nZadaj svoju prvú vetu:\n")

    while True:
        try:
            veta = input("\nTY > ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nUkončujem konzolu.")
            break

        if not veta:
            continue

        prikaz = veta.lower()

        if prikaz in ("koniec", "exit", "quit"):
            print("Konzola ukončená.")
            break

        if prikaz == "pomoc":
            print("""
Zadaj ľubovoľný text, ktorý chceš poslať ELA.
stav   - zobrazí základný stav runtime
pomoc  - zobrazí túto nápovedu
koniec - ukončí konzolu
""")
            continue

        if prikaz == "stav":
            hlavicka("AKTUÁLNY STAV ELA")
            print("Runtime: inicializovaný")
            print("Testovací režim:", ela.testovaci_rezim)
            print("Dlhodobá pamäť povolená:", ela.pamat_povolena)
            print("Stav dlhodobej pamäte:",
                  getattr(ela.pamat, "dlhodoba_stav", "neznámy"))
            print("Relácia:", RELACIA)
            continue

        print("\nELA > Spracúvam požiadavku...")

        try:
            vysledok = ela.spracuj_pozadavku(
                veta,
                identifikator_relacie=RELACIA,
                typ_vstupu="text",
                schvalene=False,
                navrhni_zapis=False,
            )
            zobraz_vysledok(vysledok)

        except Exception as e:
            print(f"\nCHYBA PRI SPRACOVANÍ: {type(e).__name__}: {e}")
            traceback.print_exc()

    return 0


if __name__ == "__main__":
    sys.exit(main())
