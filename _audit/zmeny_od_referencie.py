import hashlib
import sys
import time
from pathlib import Path

HOME = Path.home()
ROOT = HOME / "ELA-AV0.1"
VYNECH = {"__pycache__", ".pytest_cache", "_audit"}


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def subory():
    v = {}
    for p in ROOT.rglob("*"):
        if not p.is_file():
            continue
        rel = p.relative_to(ROOT)
        if any(c in VYNECH for c in rel.parts) or p.suffix == ".lock":
            continue
        v[rel.as_posix()] = p
    return v


def main():
    refs = sorted((HOME / "storage" / "shared" / "Download").glob("ELA-AV0.1_REFERENCIA_*.txt"))
    if not refs:
        print("CHYBA: referencny report neexistuje")
        return 1
    ref = refs[0]
    print("REFERENCIA", ref.name)
    ref_sha = {}
    for r in ref.read_text(encoding="utf-8").splitlines():
        c = r.split(None, 3)
        if len(c) == 4 and c[0] in ("IDENTICKY", "ZMENENY", "NOVY") and len(c[2]) == 64:
            ref_sha[c[3]] = c[2]
    teraz = subory()
    zmenene = sorted(r for r in teraz if r in ref_sha and sha(teraz[r]) != ref_sha[r])
    nove = sorted(r for r in teraz if r not in ref_sha)
    chyba = sorted(r for r in ref_sha if r not in teraz)
    def cas(r):
        return time.strftime("%m-%d %H:%M", time.localtime(teraz[r].stat().st_mtime))
    print(f"REFERENCNYCH={len(ref_sha)} TERAZ={len(teraz)}")
    print(f"== ZMENENE ({len(zmenene)})")
    for r in zmenene[:60]:
        print(f"  {cas(r)} {teraz[r].stat().st_size:7d} {r}")
    print(f"== NOVE ({len(nove)})")
    for r in nove[:60]:
        print(f"  {cas(r)} {teraz[r].stat().st_size:7d} {r}")
    print(f"== CHYBAJUCE ({len(chyba)})")
    for r in chyba[:60]:
        print("  " + r)
    return 0


if __name__ == "__main__":
    sys.exit(main())
