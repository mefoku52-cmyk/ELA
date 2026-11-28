import ast
import os
import sys

ROOT = os.path.expanduser("~/ELA-AV0.1")
SKIP = {"__pycache__", "_audit", ".git"}

def modname(rel):
    parts = rel[:-3].split(os.sep)
    if parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)

def package_of(rel):
    return rel[:-3].split(os.sep)[:-1]

def main():
    files = {}
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in SKIP]
        for name in filenames:
            if name.endswith(".py"):
                rel = os.path.relpath(os.path.join(dirpath, name), ROOT)
                m = modname(rel)
                if m:
                    files[m] = rel
    known = set(files)
    edges = {m: set() for m in known}
    for mod, rel in files.items():
        try:
            with open(os.path.join(ROOT, rel), "r", encoding="utf-8") as f:
                tree = ast.parse(f.read())
        except SyntaxError:
            continue
        pkg = package_of(rel)
        for node in ast.walk(tree):
            targets = []
            if isinstance(node, ast.Import):
                targets = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                if node.level:
                    base = pkg[: len(pkg) - (node.level - 1)]
                    full = ".".join(x for x in [".".join(base), node.module or ""] if x)
                else:
                    full = node.module or ""
                if full:
                    targets.append(full)
                    for a in node.names:
                        targets.append(full + "." + a.name)
            for t in targets:
                if t in known and t != mod:
                    edges[mod].add(t)
    inbound = {m: 0 for m in known}
    for deps in edges.values():
        for d in deps:
            inbound[d] += 1
    print("HRANY:")
    for m in sorted(edges):
        for d in sorted(edges[m]):
            print(f"  {m} -> {d}")
    print("---")
    print("MODULY_BEZ_PRICHODZIEHO_IMPORTU (okrem __init__ a testov):")
    for m in sorted(known):
        rel = files[m]
        if inbound[m] == 0 and not rel.endswith("__init__.py") and not rel.startswith("testy" + os.sep):
            print("  " + rel)
    print("---")
    print(f"MODULOV={len(known)}")
    print(f"HRAN={sum(len(v) for v in edges.values())}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
