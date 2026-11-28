import shutil
import sys
import time
from pathlib import Path

STARE_1 = """        self._odberatelia: list[Callable[[SystemovaUdalost], None]] = []
"""
NOVE_1 = """        self._odberatelia: list[Callable[[SystemovaUdalost], None]] = []
        self._chyby_odberatelov: list[str] = []
"""
STARE_2 = """            except Exception:
                pass
"""
NOVE_2 = """            except Exception as exc:
                # Chyba odberatela sa eviduje; zapis udalosti pokracuje.
                self._chyby_odberatelov.append(f"{type(exc).__name__}: {exc}")
"""
STARE_3 = """    @property
    def udalosti(self) -> list[SystemovaUdalost]:
        return list(self._udalosti)
"""
NOVE_3 = """    @property
    def udalosti(self) -> list[SystemovaUdalost]:
        return list(self._udalosti)

    @property
    def chyby_odberatelov(self) -> list[str]:
        return list(self._chyby_odberatelov)
"""
ZMENY = [(STARE_1, NOVE_1), (STARE_2, NOVE_2), (STARE_3, NOVE_3)]


def main() -> int:
    koren = Path(sys.argv[1]).expanduser()
    dry = "--dry" in sys.argv
    cesta = koren / "jadro" / "spolocne" / "udalosti.py"
    text = cesta.read_text(encoding="utf-8")
    if "_chyby_odberatelov" in text:
        print("UZ_APLIKOVANE: nic sa nezapisalo")
        return 1
    for i, (stare, _) in enumerate(ZMENY, 1):
        n = text.count(stare)
        print(f"ZMENA {i}: vyskytov={n}")
        if n != 1:
            print("CHYBA: ocakavany presne 1 vyskyt, nic sa nezapisalo")
            return 1
    if dry:
        print("DRY OK")
        return 0
    zaloha = cesta.with_name(cesta.name + ".pred_opravou_" + time.strftime("%Y%m%d_%H%M%S"))
    shutil.copy2(cesta, zaloha)
    for stare, nove in ZMENY:
        text = text.replace(stare, nove, 1)
    cesta.write_text(text, encoding="utf-8")
    print("ZAPISANE", cesta)
    print("ZALOHA", zaloha.name)
    return 0


if __name__ == "__main__":
    sys.exit(main())
