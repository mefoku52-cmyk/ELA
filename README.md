# ELA-AV0.1

Výskumný softvérový systém ELA-AV0.1 (kognitívna/agentná architektúra) so zameraním na testovateľnosť, bezpečnosť a reprodukovateľnosť.

## Stav

- Vetva práce: `fix/ela-core-integrity` (main nedotknutá)
- Predvolená bezpečnosť: `externe_modely=false`, `hardverove_akcie=false`, `vyzadovat_schvalenie_akcie=true`
- Executor: dry-run/simulácia
- Dlhodobá pamäť: predvolene zapnutá (`[pamat].dlhodoba_povolena=true`), dá sa vypnúť konfiguráciou

## Architektúra

- `jadro/` — kognícia, metakognícia, pozornosť, hypotézy, plánovanie, rozhodovanie, temporal/spatial reasoning, opakované spracovanie, model seba
- `pamat/` — pracovná pamäť, správca pamäte; pri vypnutej dlhodobej pamäti no-op fallback
- `ulozisko/` — súborová perzistencia: atomický zápis, file lock, `.bak`, obnova poškodeného hlavného súboru, bezpečné zlyhanie pri poškodení hlavného aj zálohy
- `bezpecnost/` — politika akcií, runtime kontrola, núdzové zastavenie
- `behove_prostredie/` — orchestrátor, executor, životný cyklus, kontrolovateľný autonómny beh
- `ucenie/` — spätná väzba, vyhodnocovanie, správa poznatkov
- `pozorovatelnost/` — logy, metriky, diagnostika, udalosti
- `api/` — validácia/autorizácia/rozhranie
- `testy/` — jednotkové, integračné, bezpečnostné, kontraktové, reprodukovateľnosť

## Dátový tok

1. Príjem požiadavky + korelačné ID
2. Kognícia + načítanie relevantných skúseností (ak je dlhodobá pamäť zapnutá)
3. Pozornosť a hypotézy
4. Metakognícia
5. Temporal/spatial aktualizácia, voliteľné opakované spracovanie
6. Plánovanie (dostáva kontext z pozornosti/hypotéz/metakognície/temporal-spatial/opakovania)
7. Bezpečnostná kontrola pred vykonaním
8. Executor (dry-run) iba ak povolené
9. Vyhodnotenie; ak akcia nebola vykonaná úspešne, výsledok nie je úspešný (`stav=chyba`, `kod_chyby=VYKONANIE_NEUSPESNE`)
10. Uloženie epizódy/poznatku iba ak je dlhodobá pamäť zapnutá; inak krok `dlhodoba_pamat` hlási `ulozene=false`
11. Návrat `VysledokSystemu` s krokmi, metadátami a auditovateľným stavom

## Inštalácia

```bash
python -m pip install --upgrade pip
pip install pytest
```

## Spustenie

```bash
python -c "from vstupny_bod import vytvor_system; s=vytvor_system(testovaci_rezim=True); r=s.spracuj_pozadavku('Ahoj'); print(r.stav, r.uspesna)"
```

Vypnutá dlhodobá pamäť (`konfiguracia/vychodzie_hodnoty.toml`):

```toml
[pamat]
dlhodoba_povolena = false
```

## Testovanie

```bash
python -m pytest -q
python nastroje/generovanie_reportov/vygeneruj_report_testov.py
```

Reálne reporty: `reporty/vysledky_testov.json`, `reporty/vysledky_testov.txt`. Reporty sú generované zo skutočného behu; pri `-q` môže byť summary odvodený z collected+exit code a je to explicitne uvedené.

## Obnova dlhodobej pamäte

- Úložisko: `ulozisko/data/dlhodoba_pamat.json` (test: `dlhodoba_pamat_test.json`)
- Atomický zápis: temp súbor + fsync + `os.replace`
- Záloha: `.bak` po úspešnom zápise
- Obnova: poškodený hlavný súbor sa obnoví zo `.bak`
- Bezpečné zlyhanie: ak sú poškodené hlavný aj `.bak`, vyvolá sa chyba a dáta sa neprepisujú ticho
- Súbežnosť: procesný file lock + RLock pre reentranciu v tom istom procese

## Autonómny beh

`behove_prostredie/autonomny_beh.py` poskytuje kontrolovateľný cyklus: `max_iteracii`, `stop_event`, `interval_s`, generátor/vstupy, spätná väzba. Používa existujúci orchestrátor v bezpečnom režime; nespúšťa hardvér/externé modely. Nejde o dôkaz produkčnej autonómie.

## Obmedzenia

- Žiadne tvrdenie o vedomí/všeobecnej inteligencii.
- Temporal/spatial/hypotézy/pozornosť/model seba sú implementované a zapojené, ale ich rozhodovací vplyv je obmedzený aktuálnymi pravidlami.
- Neexistujú v tomto audite samostatné spustiteľné benchmarky nad rámec pytest sady; ak budú pridané, musia byť merané a reportované oddelene.
