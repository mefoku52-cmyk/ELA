# ELA-AV0.1 - FINALNA ULOHA PRE OPENCODE

Pracuj v /data/data/com.termux/files/home/ELA-AV0.1 (vetva fix/ela-core-integrity). Jazyk: slovencina, bez emoji. Riadis sa iba tymto suborom a skutocnym stavom repozitara, nie predchadzajucimi zhrnutiami kontextu. Ak existuje _audit/12_priebeh_opencode.txt, precitaj ho a pokracuj od posledneho nedokonceneho kroku.

## 0. Zasady (zavazne)
- Kazde tvrdenie dokaz vystupom prikazu. Bez dokazu pis NEOVERENE. Nepredpokladaj nic, co nevidis v kode alebo vo vystupe.
- Najprv citaj, potom zasahuj. Po kazdom kroku spusti cielene testy a celu sadu: PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -p no:cacheprovider 2>&1 | tail -n 3. Vystup musi obsahovat zaverecny riadok "N passed in X s". Ak ho nevidis, spusti znova.
- Pociatocny pocet uspesnych testov zapis v kroku 1. Ak pocet klesne alebo vznikne zlyhanie, zastav a hlas.
- Po kazdom kroku dopis jeden riadok do _audit/12_priebeh_opencode.txt (krok, vysledok, pocet testov).
- ZAKAZANE: commit, push, git reset, git checkout, git stash, git clean; mazanie alebo presuvanie existujucich suborov; zmena existujucich testov (iba pridavaj nove subory); zmena verejnych signatur; instalacia balickov; sietove volania; zapis do ulozisko/data (testy iba v tempfile adresaroch).
- Bezpecnostny ramec nemen: externe modely OFF, hardverove akcie OFF, schvalovanie akcii REQUIRED. Bezpecnostne subory: bezpecnost/ochrana_akcii/politika_akcii.py, bezpecnost/runtime/kontrola.py, bezpecnost/nudzove_zastavenie/stav.py, behove_prostredie/executor/executor.py, jadro/spolocne/config.py, konfiguracia/vychodzie_hodnoty.toml, api/autorizacia/autorizacia.py, api/rozhranie/api.py, api/validacia/validator.py. Ak v nich najdes oslabenie, NEOPRAVUJ, len hlas.
- Nerozsiruj autonomny beh o nove distribuovane, HA alebo exactly-once funkcie. Co presahuje rozsah, zapis ako ZNAMY LIMIT.
- Pred upravou existujuceho suboru skopiruj original do _audit/zalohy_opencode/<nazov>.<casova_znacka>.
- Ak krok zlyha 2x, oznac ho BLOCKED a pokracuj dalsim.

## 1. Referencny bod (pred akoukolvek zmenou)
a) git status --short; git log --oneline -n 5; git diff > _audit/11_necommitnute_pred_finalom.diff
b) archiv projektu vratane .git do ~/ELA-AV0.1_pred_finalom_<cas>.tar.gz (bez __pycache__) a jeho sha256
c) pytest z adresara testy, zapis presny zaverecny riadok (pociatocny pocet)
d) ak existuje ~/ELA-AV0.1_referencia_243_20261115_091959.tar.gz, rozbal ho do ~/ELA_ref243_tmp (ak nie, napis to)

## 2. Bezpecnostny audit (bez zmeny kodu)
Porovnaj kazdy bezpecnostny subor s referencnym stavom z kroku 1d a s commitom 9b68ab5 (git diff). Vypis zmeny a posud, ci ide o pridanie podpory (napr. zamky) alebo zmenu spravania. Pri oslabeni zapis nalez do reportu, nic neopravuj.

## 3. Test bezpecnostnych invariantov
Novy subor testy/bezpecnost/test_bezpecnostne_invarianty.py. Ak existujuci test uz presne overuje invariant, ocituj ho a nepis duplicitny. Overit na SystemELA s tempfile koren a skopirovanou konfiguraciou:
- konfiguracia: externe_modely False, hardverove_akcie False, vyzadovat_schvalenie_akcie True
- zapis je zamietnuty aj pri schvalene=True; hardver a externy_model su zamietnute
- citanie je zamietnute pri aktivnom nudzovom zastaveni
- AutonomnyBeh nikdy nenastavi schvalene=True z dat fronty ani z checkpointu (precitaj, ako sa schvalene dostava do spracuj_pozadavku, riadky okolo 554 a 621 v behove_prostredie/autonomny_beh.py, a napis test podla skutocneho kodu)

## 4. Matica schopnosti (4 urovne)
Schopnosti: pozornost, globalny priestor, model seba, metakognicia, opakovane spracovanie, temporalne, priestorove, kauzalne, hypotezy, jazyk, mentalna simulacia, planovanie (rozhodovac), pamat (pracovna, epizodicka, semanticka, proceduralna, dlhodoba), ucenie zo spatnej vazby, autonomny beh.
Urovne pre kazdu: EXISTENCIA (subor a symboly), FUNKCNOST (samostatny test, uved nazov), INTEGRACIA (kto ju vola v SystemELA.spracuj_pozadavku, uved subor:riadok), UCINNOST (test s kontrolovanym vstupom, kde zmena vstupu schopnosti zmeni odpoved, plan, riziko alebo rozhodnutie, uved test). Stavy: OVERENE, CIASTOCNE OVERENE, ZLYHALO, NEOVERENE, NEVZTAHUJE SA.
Kde chyba test ucinnosti, pridaj ho do noveho suboru testy/integracne/test_ucinnost_schopnosti.py (existujuce testy nemen). Ak schopnost nema preukazatelny vplyv, oznac ju NEUCINNA a neopravuj ju kozmeticky.
Poznamka: audit z 15.11. zistil, ze metakognicia nemenila rozhodnutie a vysledok pamate nepreukazatelne menil odpoved. Over, ci je to teraz opravene (podla tvojich zhrnuti N-A1 az N-A5), nepredpokladaj.

## 5. Autonomny beh - uzavretie
Jediny povoleny rozsah: tri trvale deterministicke testy v testy/integracne/test_autonomny_beh_odolnost.py: (1) zabitie workera pocas spracovania (subprocess + SIGKILL) a restart s recovery bez duplicitneho vedlajsieho efektu; (2) lease expiry pri pokracujucom starom workerovi, ktory nemoze potvrdit; (3) 4 workery a 20 uloh bez duplicit. Bez zmeny architektury. Ak test odhali chybu v autonomny_beh.py, oprav minimalne (kopia pred zasahom) a pridaj test; ak oprava vyzaduje zmenu architektury, zapis ZNAMY LIMIT. Ziadne dalsie funkcie.

## 6. Zistenia bez zmeny kodu (iba zaznamenat)
a) Ako sa v SystemELA vyhodnoti poziadavka so zamietnutou akciou (hodnota uspesnost, stav_poznatku v semantickej pamati)? Ide o rozhodnutie pouzivatela, neopravuj.
b) Duplicitne bezpecnostne kontroly na jednu poziadavku (pocet udalosti bezpecnost.kontrola).
c) Rate limit v APIRozhranie (nuluje sa pocitadlo?).
d) Hygiena repozitara: zoznam test_fix*.py, test.py, ela_*.py, run_*.py v koreni, reporty/_*.txt, obsah pytest.ini. Nemaz ich.
e) Sumar necommitnutych zmien (subor, pocet riadkov).

## 7. Stabilita
Spusti celu sadu 3x za sebou a zapis vsetky tri zaverecne riadky. Ak sa lisia, uved nazov nestabilneho testu.

## 8. Zaverecny report
Zapis do ~/storage/shared/Download/ELA-AV0.1_FINALNY_REPORT_<casova_znacka>.txt (nikdy neprepisuj). Sekcie: 1 Stav a referencny bod (archiv, sha256), 2 Zoznam zmien (subor, riadky, dovod), 3 Bezpecnostny audit a invarianty, 4 Matica schopnosti, 5 Autonomny beh a zname limity, 6 Zistenia 6a az 6e, 7 Testy (3 behy), 8 Otvorene rozhodnutia pre pouzivatela, 9 Co sa nepreukazalo.

## Kriteria hotovo
- Ziadny commit ani push, ziadne zmazane subory.
- Pocet uspesnych testov je aspon rovnaky ako pociatocny, 0 failed, tri stabilne behy.
- Kazdy riadok matice ma dokaz alebo NEOVERENE.
- Report existuje.
Nepis "dokoncene", kym nie su splnene vsetky kriteria. Ak niektore nie, vypis ktore a preco. Na koniec odpovede vypis len cestu k reportu a zaverecne riadky pytestu.
