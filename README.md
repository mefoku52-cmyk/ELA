# ELA-AV0.1

ELA je experimentálny výskumný prototyp s modulmi pre textovú interpretáciu, heuristické skórovanie neistoty, pamäť, plánovanie a bezpečnostnú bránu. Prítomnosť modulu ani úspešný test nedokazuje vedomie, všeobecnú inteligenciu, empirickú kalibráciu ani multimodálne porozumenie. Audio a obrazové schopnosti sa nesmú deklarovať bez skutočného dekódovania vstupu a validačných benchmarkov.

## Bezpečnostné a súkromné predvolené nastavenia

- Externé modely a hardvérové akcie sú vypnuté. Runtime je v režime iba na čítanie.
- Trvalá pamäť je predvolene vypnutá; jej povolenie vyžaduje explicitné nastavenie `[sukromie] dlhodoba_pamat_povolena = true` v `konfiguracia/vychodzie_hodnoty.toml`. Pred zapnutím stanovte retenciu, vymazanie a prístupové pravidlá.
- Testovací režim používa oddelený súbor pamäte.
- Klientské API pole `schvalene` nie je dôveryhodným schválením; API ho odmieta. API nie je určené na vystavenie do nedôveryhodnej siete bez autentifikácie a server-side autorizácie.

## Inštalácia a testy

Vyžaduje Python 3.11 alebo novší. V čistom virtuálnom prostredí: `python -m venv .venv`, potom `source .venv/bin/activate`, `python -m pip install -r requirements-dev.txt` a `python -m pytest -q`. `pytest.ini` obmedzuje zber na kanonický adresár `testy/`; root-level pomocné skripty nie sú test suite.

## Benchmarky a obmedzenia

Aktuálne jadro je prevažne pravidlové. Kalibrácia neistoty, kvalita pamäťového vyhľadávania a kauzálne/časopriestorové predikcie si vyžadujú samostatné datasety a vyhodnotenie. Plán benchmarkov a ablácií je v [`experimenty/PROTOKOL_BENCHMARKOV.md`](experimenty/PROTOKOL_BENCHMARKOV.md); neuvádza sa žiadny neuskutočnený výsledok ako úspech.


## Overenie zlúčenia (2026-12-02)

Na zlúčenom kandidátovi bolo spustených **329 kanonických pytest testov; všetky prešli**. Pridaný regresný test overuje, že výstup čítania s `obsah=null` sa nepovažuje za úspešný a neuloží sa ako dlhodobá skúsenosť. Tento beh testov nenahrádza samostatné benchmarky ani dôkaz funkčnosti scenárov, ktoré testy nepokrývajú. `dokumentacia/zaverecny_audit.json` zostáva historickým auditom predchádzajúceho stavu.
