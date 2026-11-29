# Protokol benchmarkov ELA

Tento protokol definuje merania; výsledky zatiaľ nie sú publikované ani tvrdené ako úspešné. Každý experiment musí uložiť commit SHA, verziu Pythonu, platformu, seed, dataset, príkaz, surové výsledky a konfiguráciu. Testovacie dáta sa po vyhodnotení nesmú meniť.

## Základná matica

| Hypotéza | Dataset | Baseline | Metriky | Ablácia |
|---|---|---|---|---|
| Pamäť zlepšuje kontinuitu | Aspoň 100 párov požiadavka–relevantná epizóda s ručne označenou relevanciou | Bez dlhodobej pamäte | Recall@5, MRR, latencia p50/p95 | Vypnúť vyhľadávanie, potom stavové váženie |
| Neistota odráža chyby | Aspoň 200 označených príkladov vrátane nejednoznačných vstupov | Konštantná neistota a jednoduchá dĺžková heuristika | Brier score, ECE, presnosť podľa confidence bucketov | Vypnúť metakognitívnu vrstvu |
| Kauzálny modul rozlišuje príčinu a koreláciu | Kontrolované syntetické scenáre s intervenciami a skrytými confoundermi | Náhodný výber a pravidlo majority | Accuracy, precision/recall, kalibrácia | Odstrániť intervenčné signály |
| Časopriestorový modul predikuje trajektóriu | Aspoň 100 oddelených trajektórií; train/test rozdelenie podľa scenára | Persistence/last-value predikcia | MAE/RMSE a chyba podľa horizontu | Vypnúť temporal alebo spatial modul |

## Spustenie a reportovanie

Každý benchmark musí byť samostatný deterministický príkaz pod `experimenty/`, používať pevné seed-y, oddeliť vývojové a testovacie scenáre a ukladať CSV/JSON. Uviesť počet opakovaní, intervaly neistoty a vylúčené príklady. Zmena algoritmu po zobrazení testovacieho výsledku vyžaduje nový, dosiaľ nevidený testovací split.

Pred existenciou datasetov a spustiteľných benchmarkov sú uvedené objemy a baseline iba plánované kritériá, nie dosiahnuté výsledky.
