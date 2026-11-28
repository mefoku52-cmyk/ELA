import glob
import marshal
import sys
from pathlib import Path

ROOT = Path.home() / "ELA-AV0.1"


def prejdi(co, nazvy, retazce, pre=""):
    for c in co.co_consts:
        if hasattr(c, "co_name"):
            nazvy.append(pre + c.co_name)
            prejdi(c, nazvy, retazce, pre + c.co_name + ".")
        elif isinstance(c, str):
            retazce.add(c)
    for n in co.co_names:
        pass


def info(co):
    nazvy, retazce = [], set()
    prejdi(co, nazvy, retazce)
    return sorted(nazvy), retazce


def main():
    zdroj = (ROOT / "behove_prostredie" / "orchestrator.py").read_text(encoding="utf-8")
    nazvy_z, ret_z = info(compile(zdroj, "orchestrator.py", "exec"))
    print("ZDROJ nazvy:", nazvy_z)
    cesty = [ROOT / ".backup" / "orchestrator.pyc"] + [
        Path(p) for p in glob.glob(str(ROOT / "behove_prostredie" / "__pycache__" / "orchestrator*.pyc"))
    ]
    for cesta in cesty:
        print("==", cesta.relative_to(ROOT))
        if not cesta.is_file():
            print("  NEEXISTUJE")
            continue
        try:
            co = marshal.loads(cesta.read_bytes()[16:])
        except Exception as exc:
            print("  NECITATELNE:", type(exc).__name__, exc)
            continue
        nazvy_p, ret_p = info(co)
        print("  SHODA_NAZVOV =", nazvy_p == nazvy_z)
        print("  LEN_V_PYC (retazce) =", len(ret_p - ret_z))
        print("  LEN_V_ZDROJI (retazce) =", len(ret_z - ret_p))
        for r in sorted(ret_p - ret_z)[:8]:
            print("    pyc:", repr(r)[:90])
        for r in sorted(ret_z - ret_p)[:8]:
            print("    zdroj:", repr(r)[:90])
    return 0


if __name__ == "__main__":
    sys.exit(main())
