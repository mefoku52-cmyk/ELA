import ast
import glob
import sys
import tarfile
from pathlib import Path

ROOT = Path.home() / "ELA-AV0.1"
AKT = ROOT / "testy" / "integracne" / "test_autonomny_beh.py"
CIEL = ROOT / "testy" / "integracne" / "test_autonomny_beh_lease.py"


def main():
    archivy = sorted(glob.glob(str(Path.home() / "ELA-AV0.1_pred_finalom_*.tar.gz")))
    if not archivy:
        print("CHYBA: archiv pred finalom neexistuje")
        return 1
    with tarfile.open(archivy[-1], "r:gz") as t:
        clen = [m for m in t.getmembers() if m.name.endswith("testy/integracne/test_autonomny_beh.py")]
        if len(clen) != 1:
            print("CHYBA: zodpovedajucich suborov v archive:", len(clen))
            return 1
        stary = t.extractfile(clen[0]).read().decode("utf-8")
    akt_nazvy = {n.name for n in ast.parse(AKT.read_text(encoding="utf-8")).body
                 if isinstance(n, ast.FunctionDef) and n.name.startswith("test_")}
    riadky = stary.splitlines()
    preskoc, nove = set(), []
    for n in ast.parse(stary).body:
        if isinstance(n, ast.FunctionDef) and n.name.startswith("test_"):
            if n.name in akt_nazvy:
                start = min([n.lineno] + [d.lineno for d in n.decorator_list])
                preskoc.update(range(start, n.end_lineno + 1))
            else:
                nove.append(n.name)
    print("ARCHIV", archivy[-1])
    print("CHYBAJUCE_TESTY", nove)
    if not nove:
        print("NIC NA OBNOVU")
        return 0
    if CIEL.exists():
        print("CHYBA: cielovy subor uz existuje")
        return 1
    vystup = [r for i, r in enumerate(riadky, 1) if i not in preskoc]
    CIEL.write_text("\n".join(vystup) + "\n", encoding="utf-8")
    pocet = sum(1 for n in ast.parse(CIEL.read_text(encoding="utf-8")).body
                if isinstance(n, ast.FunctionDef) and n.name.startswith("test_"))
    print("ZAPISANE", CIEL, "testov:", pocet)
    return 0 if pocet == len(nove) else 1


if __name__ == "__main__":
    sys.exit(main())
