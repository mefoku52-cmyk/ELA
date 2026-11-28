import os
import sys

ROOT = os.path.expanduser("~/ELA-AV0.1")
SKIP = {"__pycache__", "_audit", ".git"}

def main():
    empty_init = []
    empty_other = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in SKIP]
        for name in filenames:
            if name.endswith(".py") and os.path.getsize(os.path.join(dirpath, name)) == 0:
                rel = os.path.relpath(os.path.join(dirpath, name), ROOT)
                (empty_init if name == "__init__.py" else empty_other).append(rel)
    print("PRAZDNE_NE_INIT:")
    for r in sorted(empty_other):
        print("  " + r)
    print(f"PRAZDNE_INIT_POCET={len(empty_init)}")
    print(f"PRAZDNE_NE_INIT_POCET={len(empty_other)}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
