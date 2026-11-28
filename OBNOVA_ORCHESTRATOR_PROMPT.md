# ELA-AV0.1 — OBNOVA ORCHESTRÁTORA A NÁSLEDNÁ INTEGRÁCIA

Pracuješ v existujúcom projekte ELA-AV0.1.

PRIORITA: OBNOVIŤ PÔVODNÝ FUNKČNÝ ORCHESTRÁTOR.
AŽ POTOM INTEGROVAŤ NOVÉ TEMPORÁLNE A PRIESTOROVÉ VRSTVY.

## ZÁKAZY

- Žiadny reset, rebuild ani vytváranie nového projektu.
- Nemaž existujúce súbory, moduly, testy ani pamäťové dáta.
- Nenahrádzaj existujúcu architektúru zjednodušenou implementáciou.
- Nemeň verejné API a dátové kontrakty bez preukázanej nevyhnutnosti.
- Neprepisuj ani nemaž pôvodný `.pyc`.
- Žiadny Git reset, commit, push ani deploy.
- Nevykonávaj zmeny v pamäťových dátach.
- Nepovažuj úspešný import alebo všeobecný E2E test za dôkaz funkčnej integrácie.

## FÁZA 1 — ZÁCHRANA PÔVODNÉHO ORCHESTRÁTORA

Poškodený súbor:

`behove_prostredie/orchestrator.py`

Obnovovací zdroj:

`behove_prostredie/__pycache__/orchestrator.cpython-314.pyc`

Pôvodný bytecode obsahuje `KontextBehu` a `SystemELA` vrátane metód:

- `__init__`
- `spracuj_pozadavku`
- `pridaj_spatnu_vazbu`
- `ukonci`

Najskôr vytvor bezpečné zálohy poškodeného zdroja, `.pyc` a relevantných súborov mimo pracovných súborov projektu. Ak je možné bezpečne zálohovať celý projekt, urob to. Over voľné miesto.

Použi Python 3.14 bytecode ako primárny dôkaz pôvodného správania. Rekonštruuj celé telá metód, vrátane:

- importov a závislostí,
- inicializácie komponentov,
- registrácie životného cyklu,
- kognitívneho spracovania,
- metakognitívneho vyhodnotenia,
- pamäťového kontextu,
- plánovania,
- bezpečnostných kontrol,
- schvaľovania a vykonávania akcií,
- výsledkov, udalostí a metrík,
- výnimiek a chybových vetiev,
- spätnej väzby a ukončenia systému.

Zachovaj pôvodné rozhrania a kontrakty. Použi existujúce zdrojové moduly a testy na doplnenie miest, ktoré bytecode neumožňuje jednoznačne rekonštruovať.

Nekopíruj `riadiaci_beh.py` do orchestrátora. Nie je to pôvodný orchestrátor.

## FÁZA 2 — OVERENIE OBNOVY

Over:

1. `python3 -m py_compile behove_prostredie/orchestrator.py`
2. Import `SystemELA` z pôvodného modulu.
3. Konštrukciu `SystemELA(testovaci_rezim=True)`.
4. Spracovanie požiadavky cez `spracuj_pozadavku()`.
5. Pamäť, kogníciu, metakogníciu a plánovanie.
6. Bezpečnostné kontroly a vykonávanie akcií.
7. Spätnú väzbu a ukončenie.
8. Integrácie cez `behove_prostredie/most.py` a `vstupny_bod.py`.
9. Existujúce integračné a reprodukovateľnostné testy.
10. Celý test suite.

Ak sa objaví chyba, oprav ju bez odstraňovania pôvodnej funkcionality.

Pred pokračovaním do ďalšej fázy musí byť obnova zdokumentovaná a regresné výsledky zaznamenané.

## FÁZA 3 — INTEGRÁCIA NOVÝCH VRSTIEV

Až po úspešnej obnove zapoj existujúce moduly:

- `jadro/temporal/temporal_uvahovanie.py`
- `jadro/spatial/spatialni_uvahovanie.py`

Nevytváraj ich duplikáty. Najskôr preskúmaj ich reálne rozhrania a závislosti.

Integruj ich do existujúceho toku `SystemELA.spracuj_pozadavku()`.

Ich výstupy musia skutočne vstupovať do ďalšieho spracovania a ovplyvňovať plánovanie alebo rozhodovanie. Nestačí ich iba importovať, inicializovať alebo zavolať bez použitia výsledkov.

Vytvor behaviorálne testy, ktoré preukážu:

- rozdielne časové vstupy vedú k relevantne rozdielnym výsledkom,
- rozdielne priestorové vstupy vedú k relevantne rozdielnym výsledkom,
- výsledky oboch vrstiev sa dostanú do rozhodovania,
- bežný tok bez týchto vstupov zostáva funkčný,
- pamäť, bezpečnosť a pôvodné funkcie zostávajú zachované.

## FÁZA 4 — ZÁVEREČNÝ AUDIT

V reporte presne uveď:

- obnovené metódy a ich pôvod,
- rekonštruované časti a mieru istoty,
- všetky zmenené súbory,
- zachované API a dátové kontrakty,
- konkrétny dátový tok nových vrstiev,
- behaviorálne dôkazy ich vplyvu na rozhodovanie,
- počet úspešných, neúspešných a preskočených testov,
- prípadné zmeny dátových súborov,
- nevyriešené riziká.

Nepíš, že je niečo integrované, pokiaľ to nepreukazujú testy a skutočný tok dát.

Postupuj autonómne po funkčných celkoch. Nežiadaj súhlas pri každom malom kroku. Ak narazíš na riziko poškodenia existujúcich dát alebo nevieš rekonštruovať kritickú časť, zastav zápis a oznám presný problém.

HLAVNÉ PORADIE:
1. Zachrániť pôvodný orchestrátor.
2. Overiť jeho pôvodnú funkcionalitu.
3. Integrovať temporálne a priestorové vrstvy.
4. Overiť celý systém bez regresií.

ZACHOVAJ EXISTUJÚCU ELA-AV0.1. NEREŠTARTUJ JU OD NULY.
