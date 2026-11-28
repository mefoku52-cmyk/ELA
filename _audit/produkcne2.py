import os
import sys
from collections import defaultdict

BAZA = os.path.expanduser("~/ELA-AV0.1/_audit")

def main():
    moduly = {}
    balicky = set()
    with open(os.path.join(BAZA, "01_inventura.txt"), encoding="utf-8") as f:
        for riadok in f:
            casti = riadok.split()
            if not casti or not casti[-1].endswith(".py"):
                continue
            rel = casti[-1]
            cesta = rel[:-3].split("/")
            if cesta[-1] == "__init__":
                cesta = cesta[:-1]
                if cesta:
                    balicky.add(".".join(cesta))
                continue
            moduly[".".join(cesta)] = rel
    importeri = defaultdict(set)
    with open(os.path.join(BAZA, "03_zavislosti.txt"), encoding="utf-8") as f:
        for riadok in f:
            if " -> " not in riadok:
                continue
            zdroj, ciel = [c.strip() for c in riadok.split(" -> ", 1)]
            if zdroj in balicky or zdroj.startswith("testy."):
                continue
            importeri[ciel].add(zdroj)
    print("BEZ_PRODUKCNEHO_IMPORTU (okrem __init__ a testov):")
    pocet = 0
    for m in sorted(moduly):
        if m.startswith("testy."):
            continue
        if not importeri.get(m):
            print("  " + moduly[m])
            pocet += 1
    print(f"POCET={pocet}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
