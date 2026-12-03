# Lifecycle autonómneho workera ELA

## Rozsah a stav

ELA obsahuje konečný, explicitne spúšťaný worker nad trvalou frontou. `SystemELA` poskytuje kanonickú cestu iniciatívnej fronty v `system.autonomna_fronta_cesta` (v rámci koreňa systému `ulozisko/data/autonomny/fronta.json`). `AutonomnyBeh.spust()` frontu spracúva iba vtedy, keď sa worker vytvorí s touto cestou alebo s inou explicitnou `fronta_cesta`.

Worker nie je daemon a po štarte operačného systému alebo procesu sa sám nespustí. Nie je tu supervisor, služba systemd ani nekonečný poll loop. Prevádzkovateľ musí vytvoriť `SystemELA`, vytvoriť `AutonomnyBeh` s rovnakým koreňom/cestou fronty a zavolať `spust()` s konečným `max_iteracii`. Tento rozdiel je zámerne uvedený: queue/recovery kód nedokazuje automatické produkčné spúšťanie.

## Explicitný cyklus

```python
from behove_prostredie.autonomny_beh import AutonomnyBeh
from behove_prostredie.orchestrator import SystemELA

system = SystemELA(koren=KOREN_SYSTEMU)
worker = AutonomnyBeh(
    system,
    fronta_cesta=system.autonomna_fronta_cesta,
    checkpoint_cesta=KOREN_SYSTEMU / "ulozisko" / "data" / "autonomny" / "checkpoint.json",
    worker_id="ela-worker-1",
)
stav = worker.spust(max_iteracii=10, obnov_z_checkpointu=True)
```

`spust()` sa vráti po dosiahnutí limitu iterácií, vyprázdnení dostupnej fronty, stop signále, núdzovom zastavení alebo chybe. Stav vracia v `StavAutonomnehoBehu`; pri chybe sa chyba uvádza v `stav.chyba`. Ďalší cyklus či opätovné spustenie je samostatná operácia.

## Trvalá fronta, lease a obnova

Fronta používa atomický JSON zápis a súborový lock. Záznam má stabilné ID, počet pokusov, stav, výsledok a lease vlastníka/tokenu. Neplatný alebo expirovaný lease možno prevziať; worker bez aktuálneho vlastníka/tokenu úlohu nepotvrdí. Po spracovaní sa najprv trvalo potvrdí frontová úloha a až potom sa aktualizuje checkpoint. Ak proces skončí po ACK a pred checkpointom, fronta zostáva autoritatívnym zdrojom dokončenia. Idempotency journal orchestrátora zabraňuje opakovanému vykonaniu už dokončenej požiadavky pri obnove po páde pred ACK.

Bežné chyby sa vracajú do fronty až do limitu pokusov. Predvolený limit novej úlohy je 3; po jeho vyčerpaní má záznam terminálny stav `zlyhala` a worker ho automaticky nevyberá. Kritická chyba idempotencie sa označí ako terminálna zlyhaná úloha hneď, pretože bezpečný retry nemožno dokázať. Stav fronty poskytuje počty `caka`, `spracovava_sa`, `dokoncene` a `zlyhala`; terminálne záznamy vyžadujú manuálne preskúmanie/opravný postup, ktorý projekt zatiaľ nedefinuje.

Checkpoint sa zapisuje atomicky a používa záložný `.bak`. Obnova checkpointu obnovuje stav workera, nie automatický procesový supervisor. Po reštarte sa musí použiť rovnaká trvalá cesta fronty a checkpointu a explicitne zavolať `spust(obnov_z_checkpointu=True)`.

## Stop a bezpečnosť

Pred rezerváciou ďalšej úlohy worker kontroluje stop event a núdzové zastavenie. Ak je núdzové zastavenie aktívne pred rezerváciou, úloha ostáva čakať vo fronte. Pri stop evente pred spracovaním sa rezervovaná úloha vráti do fronty. Stop event ani núdzové zastavenie však nemožno považovať za garantované prerušenie už bežiacej synchronnej akcie; aktuálne sa kontrolujú na hraniciach cyklu. Akcie naďalej prechádzajú runtime bezpečnostnou kontrolou a `schvalene` má predvolenú hodnotu `False`. Tento dokument neudeľuje súhlas na hardvérové, externé ani iné rizikové akcie.

Metakognitívna iniciatíva sa môže trvalo zaradiť do rovnakej fronty. Samotné zaradenie nespúšťa worker automaticky. Worker prenáša typ frontovej úlohy do metadát, aby spracovanie iniciatívy nevytváralo nekonečné vnorené iniciatívy. Spätná väzba sa nezaznamená iba na základe úspešného spracovania; vyžaduje explicitný stav cieľa a zdroj overenia.

## Dôkazy testami a hranice

Regresie v `testy/integracne/test_autonomny_beh_odolnost.py` pokrývajú samostatný proces, jeho zabitie počas spracovania, expiráciu lease, nový worker, idempotentný cache hit a jediný trvalý vedľajší efekt. `testy/integracne/test_idempotency_safety.py` pokrýva pád po ACK pred checkpointom a obnovu z fronty bez opakovania vedľajšieho účinku. `testy/integracne/test_autonomny_lifecycle.py` pokrýva konečný počet pokusov a zachovanie čakajúcej úlohy pri núdzovom zastavení.

Tieto testy preukazujú obnoviteľnosť lokálnej implementácie v testovacom procese a na testovacom súborovom úložisku. Nepreukazujú automatické spustenie workera po reštarte hostiteľa, odolnosť voči strate disku, bezpečnosť sieťového/zdieľaného filesystemu, horizontálne nasadenie ani prerušenie akcie uprostred vykonávania. Produkčná kontinuálna autonómia preto zostáva nepreukázaná.
