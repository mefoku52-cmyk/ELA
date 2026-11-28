import os
import sys
import tarfile
import time

ROOT = os.path.expanduser("~/ELA-AV0.1")
OUT = os.path.join(ROOT, "_audit", "04_kandidati.txt")

def skip(name):
    return name == "__pycache__" or name.startswith(".")

def main():
    kandidati = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if not skip(d) and d != "_audit"]
        if not os.path.isfile(os.path.join(dirpath, "__init__.py")):
            continue
        for d in dirnames:
            full = os.path.join(dirpath, d)
            if os.listdir(full) == []:
                kandidati.append(os.path.relpath(full, ROOT))
    kandidati.sort()
    with open(OUT, "w", encoding="utf-8") as f:
        f.write("\n".join(kandidati) + ("\n" if kandidati else ""))
    ts = time.strftime("%Y%m%d_%H%M%S")
    zaloha = os.path.expanduser(f"~/ELA-AV0.1_zaloha_{ts}.tar.gz")
    with tarfile.open(zaloha, "w:gz") as tar:
        tar.add(ROOT, arcname="ELA-AV0.1",
                filter=lambda ti: None if "__pycache__" in ti.name else ti)
    with tarfile.open(zaloha, "r:gz") as tar:
        clenov = len(tar.getnames())
    print(f"KANDIDATOV={len(kandidati)}")
    print(f"ZALOHA={zaloha}")
    print(f"ZALOHA_CLENOV={clenov}")
    return 0 if clenov > 0 else 1

if __name__ == "__main__":
    sys.exit(main())
