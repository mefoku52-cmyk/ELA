import os
import sys

ROOT = os.path.expanduser("~/ELA-AV0.1")
VSTUP = os.path.join(ROOT, "_audit", "04_kandidati.txt")
VYSTUP = os.path.join(ROOT, "_audit", "05_vytvorene.txt")

def main():
    if not os.path.isfile(VSTUP):
        print("CHYBA: chyba 04_kandidati.txt")
        return 1
    with open(VSTUP, encoding="utf-8") as f:
        kandidati = [r.strip() for r in f if r.strip()]
    vytvorene = []
    preskocene = 0
    for rel in kandidati:
        adresar = os.path.join(ROOT, rel)
        cielovy = os.path.join(adresar, "__init__.py")
        if not os.path.isdir(adresar):
            print(f"PRESKOCENE (adresar neexistuje): {rel}")
            preskocene += 1
            continue
        try:
            open(cielovy, "x").close()
            vytvorene.append(os.path.join(rel, "__init__.py"))
        except FileExistsError:
            print(f"PRESKOCENE (uz existuje): {rel}")
            preskocene += 1
    with open(VYSTUP, "w", encoding="utf-8") as f:
        f.write("\n".join(vytvorene) + ("\n" if vytvorene else ""))
    print(f"VYTVORENE={len(vytvorene)}")
    print(f"PRESKOCENE={preskocene}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
