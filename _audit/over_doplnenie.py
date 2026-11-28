import importlib
import os
import py_compile
import sys

ROOT = os.path.expanduser("~/ELA-AV0.1")
VSTUP = os.path.join(ROOT, "_audit", "05_vytvorene.txt")

def main():
    sys.path.insert(0, ROOT)
    with open(VSTUP, encoding="utf-8") as f:
        subory = [r.strip() for r in f if r.strip()]
    chyby = 0
    for rel in subory:
        full = os.path.join(ROOT, rel)
        try:
            assert os.path.isfile(full), "neexistuje"
            assert os.path.getsize(full) == 0, "nie je prazdny"
            py_compile.compile(full, doraise=True)
            balicek = os.path.dirname(rel).replace(os.sep, ".")
            importlib.import_module(balicek)
        except Exception as exc:
            chyby += 1
            print(f"CHYBA: {rel}: {exc}")
    print(f"KONTROLOVANYCH={len(subory)}")
    print(f"CHYB={chyby}")
    return 1 if chyby else 0

if __name__ == "__main__":
    sys.exit(main())
