import hashlib
import shutil
import sys
import tempfile
import traceback
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path.home() / "ELA-AV0.1"
sys.path.insert(0, str(ROOT))

CHYBY = []


def over(podmienka, popis):
    print(f"  [{'OK' if podmienka else 'ZLYHALO'}] {popis}")
    if not podmienka:
        CHYBY.append(popis)


def sha(cesta):
    return hashlib.sha256(cesta.read_bytes()).hexdigest() if cesta.is_file() else "NEEXISTUJE"


def scenar(nazov, funkcia):
    print(f"== {nazov}")
    try:
        funkcia()
    except Exception:
        CHYBY.append(f"{nazov}: vynimka")
        print("  [ZLYHALO] vynimka:")
        traceback.print_exc()


def main():
    from behove_prostredie.orchestrator import SystemELA
    from behove_prostredie.most import MostSystemu
    from vstupny_bod import vytvor_system, vytvor_api

    pamat_projektu = ROOT / "ulozisko" / "data" / "dlhodoba_pamat.json"
    pamat_pred = sha(pamat_projektu)
    stav = {}

    with tempfile.TemporaryDirectory(dir=str(Path.home()), prefix="ela_smoke_") as tmp:
        koren = Path(tmp)
        (koren / "konfiguracia").mkdir()
        shutil.copy2(ROOT / "konfiguracia" / "vychodzie_hodnoty.toml",
                     koren / "konfiguracia" / "vychodzie_hodnoty.toml")

        def a_pozitivny():
            s1 = SystemELA(koren, testovaci_rezim=True)
            stav["s1"] = s1
            b = s1.konfiguracia.bezpecnost
            over(b.externe_modely is False, "externe_modely = False")
            over(b.hardverove_akcie is False, "hardverove_akcie = False")
            over(b.vyzadovat_schvalenie_akcie is True, "vyzadovat_schvalenie_akcie = True")
            v = s1.spracuj_pozadavku("Ahoj, toto je test toku", "rel_a")
            nazvy = [k.nazov_kroku for k in v.kroky]
            print("  kroky:", nazvy)
            over(v.stav == "dokoncena" and v.uspesna, "stav dokoncena, uspesna")
            over(v.vykonana_akcia is True, "vykonana_akcia (dry-run citanie)")
            over(nazvy == ["prijem", "kognicia", "metakognicia", "planovanie",
                           "bezpecnost", "vykonanie", "vyhodnotenie", "dlhodoba_pamat"],
                 "vsetkych 8 krokov v ocakavanom poradi")
            kontroly = [u for u in s1.udalosti.udalosti if u.typ == "bezpecnost.kontrola"]
            print("  INFO: udalosti bezpecnost.kontrola na jednu poziadavku =", len(kontroly))
            stav["epizoda1"] = v.metadata.get("epizoda_id")

        def b_negativny():
            s1 = stav["s1"]
            n = s1.spracuj_pozadavku("Zapis nieco", "rel_a", navrhni_zapis=True, schvalene=True)
            over(n.navrh_akcie is not None and n.navrh_akcie.typ_akcie == "zapis", "navrh akcie je typu zapis")
            over(n.stav == "zamietnuta", "stav zamietnuta aj pri schvalene=True")
            over(n.vykonana_akcia is False, "akcia nebola vykonana")
            over(n.kod_chyby == "AKCIA_ZAMIETNUTA", "kod_chyby AKCIA_ZAMIETNUTA")

        def c_kontinuita():
            s2 = SystemELA(koren, testovaci_rezim=True)
            stav["s2"] = s2
            v2 = s2.spracuj_pozadavku("Ahoj, toto je test toku", "rel_b")
            kog = [k for k in v2.kroky if k.nazov_kroku == "kognicia"][0]
            nac = kog.vystup.get("nacitane_skusenosti", 0)
            print("  INFO: nacitane skusenosti v novej instancii =", nac)
            over(nac >= 1, "nova instancia nacitala skusenost z perzistencie")
            print("  INFO: epizoda_id prva =", stav.get("epizoda1"), "| druha =", v2.metadata.get("epizoda_id"))

        def d_spatna_vazba():
            fb = stav["s2"].pridaj_spatnu_vazbu("pozitivne", "v poriadku", kontext="Ahoj, toto je test toku")
            over(fb["ucenie"]["uspesne"] is True, "spatna vazba spracovana")

        def e_api_a_most():
            s3 = vytvor_system(koren, testovaci_rezim=True)
            api = vytvor_api(s3)
            o = api.poziadavka("Ahoj z API", "rel_api")
            over(o.kod == 200 and o.uspesna, "API vrati kod 200")
            over(isinstance(o.data, dict) and o.data.get("stav") == "dokoncena", "API data: stav dokoncena")
            over(api.poziadavka("   ", "rel_api").kod == 400, "prazdny vstup: kod 400")
            over(api.poziadavka("x", "rel_api", typ_vstupu="video").kod == 400, "nepodporovany typ: kod 400")
            prenos = MostSystemu(s3).ako_prenos()
            out = prenos({"identifikator": "z1", "obsah": "Ahoj cez most",
                          "identifikator_relacie": "rel_most", "typ_vstupu": "text"})
            over(out["uspesna"] is True and out["identifikator_ziadosti"] == "z1", "most P0 vrati odpoved")

        for nazov, fn in [("A pozitivny tok", a_pozitivny), ("B negativny scenar", b_negativny),
                          ("C kontinuita medzi instanciami", c_kontinuita),
                          ("D spatna vazba", d_spatna_vazba), ("E API a most", e_api_a_most)]:
            scenar(nazov, fn)

    print("== F pamat projektu")
    over(sha(pamat_projektu) == pamat_pred, "dlhodoba_pamat.json projektu nezmeneny")
    print(f"CHYB={len(CHYBY)}")
    return 1 if CHYBY else 0


if __name__ == "__main__":
    sys.exit(main())
