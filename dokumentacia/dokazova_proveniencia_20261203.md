# ELA-AV0.1 — dôkazová proveniencia a stav opráv k 3. 12. 2026

Tento dodatok aktualizuje audit z 2. 12. 2026. Hodnotí doložené správanie a hranice; zelená testovacia sada sama osebe neznamená dokončenie ELA ani produkčnú pripravenosť.

## Stav sedemstupňového plánu

| Etapa | Stav a dôkaz |
|---|---|
| 1. Pravdivosť výsledkov akcií (P1) | Opravená a pokrytá regresiami v commite `c18efc2cd1d8021dfcd7d6eddb79a51dfb765323`; kontrakt vyžaduje textový obsah a zdroj a default handler nepredstiera externé čítanie. |
| 2. AIChat bezpečnostná brána (P1) | Opravená v `c18efc2`; vyžadujú sa oba nezávislé prepínače, výstup externého modelu neprepisuje internú odpoveď. |
| 3. Pravdivá evaluácia cieľov (P2) | Opravená v `2626f898ca63f9e6821d72615048e53feb9dde97`; úspech spracovania je oddelený od explicitného overenia cieľa. Bez zdroja overenia cieľ nie je označený za splnený. |
| 4. Vlastná iniciatíva → trvalá fronta (P2) | Prepojená v `f9d797a2141dfa3719d3c08dee42845b86e5a162`; stabilná deduplikácia a E2E cesta od metakognitívneho signálu cez frontu po worker. |
| 5. Kontinuita/lifecycle (P2) | Doložená lokálna obnova fronty a lifecycle hranice v `76c0f1b213d3f3e1e2846b5b05a5d3f8f4cf295c`; subprocess, lease, idempotentná obnova, dead-letter a núdzové zastavenie majú regresie. Automatický supervisor/samoštart po reštarte hostiteľa nie je implementovaný ani preukázaný. |
| 6. Simulácia → rozhodovanie (P2) | **Rozsahové rozhodnutie: zachovať simuláciu a priestorové/časové predikcie ako experimentálne, oddelené moduly, kým neexistuje akčne špecifický a overiteľný kontrakt. Prepojenie do plánovacieho rozhodnutia NIE JE implementované a uzavretá slučka NIE JE preukázaná.** Komponenty zatiaľ nevytvárajú porovnateľné kandidátne akcie s dôkazom následkov; mentálny simulátor počíta zjednodušené skóre z priority/neistoty a priestorová extrapolácia je odhad s istotou 0,5 v stave čakania na časovo zhodné pozorovanie. Vynútené použitie ako rozhodovacieho dôkazu by bolo neopodstatnené. Nová regresia `testy/jednotkove/test_rozhodovaci_simulacny_hint.py` dokazuje len bezpečnostnú hranicu: samotné identifikátory/neoverený stav predikcie nemenia typ akcie, režim odpovede, riziko, plán ani schvaľovací stav. **Táto regresia nedokazuje, že simulácia mení voľbu plánu. Etapa je uzavretá iba vetvou „explicitne oddelený experimentálny modul“ z auditu, nie ako implementácia feedback slučky.** |
| 7. Dôkazová dokumentácia (P3) | Tento záznam a úplný log kanonického testu boli pridané; log obsahuje SHA, prostredie, príkaz, čas, úplný pytest výstup a návratový kód. |

## Overiteľný testovací beh

- **Testovaný kód SHA:** `6b2e71bab2c23bd8d17d94aa553b4e55335240f9` (vrátane regresie pre etapu 6).
- **Branch:** `merge/work-into-main`; pri behu HEAD zodpovedal `origin/main`.
- **Prostredie:** Manus Sandbox, Linux `aarch64`, kernel `6.18.38+`; Python `3.12.3`.
- **Presný príkaz:** `python -m pytest -q`.
- **Čas behu (UTC):** začiatok `2026-12-03T01:24:14Z`, koniec `2026-12-03T01:24:24Z`.
- **Výsledok:** `349 passed in 9.72s`; návratový kód `0`.
- **Úplný surový log:** [`pytest-6b2e71bab2c23bd8d17d94aa553b4e55335240f9.log`](test_logs/pytest-6b2e71bab2c23bd8d17d94aa553b4e55335240f9.log).
- **Cielená regresia etapy 6:** `python -m pytest -q testy/jednotkove/test_rozhodovaci_simulacny_hint.py` — `1 passed in 0.04s`.
- **Commit regresie:** `6b2e71bab2c23bd8d17d94aa553b4e55335240f9`, pushnutý fast-forward na `origin/main`.

Predchádzajúce etapové počty (337, 342, 343, 346, 348) sú prevzaté z doloženého stavu predchádzajúcej práce a patria k jej príslušným commitom. V tomto prostredí sa k nim znovu negeneroval samostatný plný pytest log; aktuálny reprodukovateľný plný beh je vyššie. Historické Termux čísla `334/337/345` a `332 passed, 13 failed` zostávajú **neoverené**: pôvodné logy/reporty so SHA a prostredím neboli k dispozícii.

## Čo zostáva nepreukázané

- Simulačný výsledok nemení dnešný plán; nejde o implementovanú predikcia → rozhodnutie → akcia → pozorovanie → vyhodnotenie → úprava slučku.
- Samoštart workera/supervisor po reštarte hostiteľa, kontinuita celého kognitívneho stavu a produkčná dostupnosť nie sú doložené.
- Sémantické splnenie ľubovoľného používateľského cieľa bez explicitného externého/pozorovateľného overenia nie je doložené; evaluator po P2 správne ponecháva cieľ neoverený.
- Izolácia ľubovoľného používateľom dodaného handlera na úrovni OS sandboxu nie je preukázaná.
- Historické Termux výsledky bez pôvodných logov nie je možné zosúladiť.

**Záver:** potvrdený je testovaný integračný prototyp s bezpečnostnými obmedzeniami a dokončenými opravami etáp 1–5, plus explicitne oddelená experimentálna simulácia (etapa 6 scope branch) a P3 dôkazový záznam. ELA ako celok ani neobmedzená/produkčná autonómia nie sú týmto dokončené alebo certifikované.
