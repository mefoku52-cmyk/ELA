import ast
import hashlib
import sys
import time
from pathlib import Path

sys.dont_write_bytecode = True
HOME = Path.home()
ROOT = HOME / "ELA-AV0.1"
ZALOHA = HOME / "ELA_obnova" / "ELA-AV0.1"
VYNECH_ADRESARE = {"__pycache__", ".pytest_cache", "_audit"}
VYNECH_PRIPONY = {".lock"}


def subory(koren):
    vys = {}
    for p in koren.rglob("*"):
        if not p.is_file():
            continue
        rel = p.relative_to(koren)
        if any(c in VYNECH_ADRESARE for c in rel.parts) or p.suffix in VYNECH_PRIPONY:
            continue
        vys[rel.as_posix()] = p
    return vys


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def prazdne_telo(uzol):
    telo = list(uzol.body)
    if telo and isinstance(telo[0], ast.Expr) and isinstance(getattr(telo[0], "value", None), ast.Constant) \
            and isinstance(telo[0].value.value, str):
        telo = telo[1:]
    return all(isinstance(s, ast.Pass) or (isinstance(s, ast.Expr) and isinstance(getattr(s, "value", None), ast.Constant)
               and s.value.value is Ellipsis) for s in telo)


def je_abstraktna(uzol):
    for d in uzol.decorator_list:
        n = d.id if isinstance(d, ast.Name) else getattr(d, "attr", "")
        if n == "abstractmethod":
            return True
    return False


def analyzuj(p):
    text = p.read_text(encoding="utf-8")
    r = {"tried": 0, "funkcii": 0, "metod": 0, "prazdne": [], "pass_except": [], "todo": [], "chyba": None}
    try:
        strom = ast.parse(text)
    except SyntaxError as exc:
        r["chyba"] = f"SYNTAX: {exc}"
        return r
    for uzol in ast.walk(strom):
        if isinstance(uzol, ast.ClassDef):
            r["tried"] += 1
            for d in uzol.body:
                if isinstance(d, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    r["metod"] += 1
        elif isinstance(uzol, (ast.FunctionDef, ast.AsyncFunctionDef)):
            r["funkcii"] += 1
            if prazdne_telo(uzol) and not je_abstraktna(uzol):
                r["prazdne"].append(f"{uzol.name}:{uzol.lineno}")
        elif isinstance(uzol, ast.ExceptHandler):
            if len(uzol.body) == 1 and isinstance(uzol.body[0], ast.Pass):
                r["pass_except"].append(uzol.lineno)
    for i, riadok in enumerate(text.splitlines(), 1):
        u = riadok.upper()
        if "TODO" in u or "FIXME" in u:
            r["todo"].append(i)
    return r


def main():
    teraz = subory(ROOT)
    zaloha = subory(ZALOHA) if ZALOHA.is_dir() else {}
    ts = time.strftime("%Y%m%d_%H%M%S")
    dl = HOME / "storage" / "shared" / "Download"
    ciel = (dl if dl.is_dir() else HOME) / f"ELA-AV0.1_REFERENCIA_{ts}.txt"
    riadky = [f"ELA-AV0.1 REFERENCIA {ts}", f"ZALOHA_PORVNANIE={'ano' if zaloha else 'NIE (chyba ' + str(ZALOHA) + ')'}", ""]
    suhrn = {"IDENTICKY": 0, "ZMENENY": 0, "NOVY": 0}
    suma = {"tried": 0, "funkcii": 0, "metod": 0}
    problemy = []
    riadky.append("== SUBORY (stav, bajty, sha256, cesta)")
    for rel in sorted(teraz):
        p = teraz[rel]
        h = sha(p)
        if rel not in zaloha:
            stav = "NOVY"
        else:
            stav = "IDENTICKY" if sha(zaloha[rel]) == h else "ZMENENY"
        suhrn[stav] += 1
        riadky.append(f"{stav:9s} {p.stat().st_size:8d} {h} {rel}")
        if p.suffix == ".py":
            a = analyzuj(p)
            for k in suma:
                suma[k] += a[k]
            if a["chyba"]:
                problemy.append(f"{rel}: {a['chyba']}")
            if a["prazdne"]:
                problemy.append(f"{rel}: prazdne funkcie {a['prazdne']}")
            if a["pass_except"]:
                problemy.append(f"{rel}: except s pass na riadkoch {a['pass_except']}")
            if a["todo"]:
                problemy.append(f"{rel}: TODO/FIXME (textovy vyskyt) na riadkoch {a['todo'][:10]}")
    chyba_oproti = sorted(set(zaloha) - set(teraz))
    riadky += ["", "== CHYBA OPROTI ZALOHE (v zalohe, nie v projekte)"] + (chyba_oproti or ["(ziadne)"])
    riadky += ["", "== PROBLEMY ZO STATICKEJ ANALYZY (kandidati, nie dokaz chyby)"] + (problemy or ["(ziadne)"])
    riadky += ["", "== SUHRN", f"SUBOROV={len(teraz)}", f"TRIED={suma['tried']}", f"FUNKCII={suma['funkcii']}",
               f"METOD={suma['metod']}", f"IDENTICKY={suhrn['IDENTICKY']}", f"ZMENENY={suhrn['ZMENENY']}", f"NOVY={suhrn['NOVY']}"]
    with open(ciel, "x", encoding="utf-8") as f:
        f.write("\n".join(riadky) + "\n")
    print("REPORT", ciel)
    for r in riadky[-9:]:
        print(r)
    print(f"PROBLEMOV={len(problemy)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
