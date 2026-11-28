import os
import sys
from collections import defaultdict

SUBOR = os.path.expanduser("~/ELA-AV0.1/_audit/03_zavislosti.txt")

def main():
    importeri = defaultdict(set)
    odchadzajuce = defaultdict(set)
    with open(SUBOR, encoding="utf-8") as f:
        for riadok in f:
            if " -> " not in riadok:
                continue
            zdroj, cielovy = [c.strip() for c in riadok.split(" -> ", 1)]
            importeri[cielovy].add(zdroj)
            odchadzajuce[zdroj].add(cielovy)
    print("IBA_TESTY_IMPORTUJU:")
    pocet = 0
    for cielovy in sorted(importeri):
        if all(z.startswith("testy.") for z in importeri[cielovy]):
            if not cielovy.startswith("testy."):
                print("  " + cielovy)
                pocet += 1
    print(f"IBA_TESTY_POCET={pocet}")
    print("---")
    print("SYSTEMELA_IMPORTUJE (behove_prostredie.orchestrator):")
    for c in sorted(odchadzajuce.get("behove_prostredie.orchestrator", [])):
        print("  " + c)
    print("---")
    print("SYSTEMELA_IMPORTOVANY_Z:")
    for z in sorted(importeri.get("behove_prostredie.orchestrator", [])):
        print("  " + z)
    return 0

if __name__ == "__main__":
    sys.exit(main())
