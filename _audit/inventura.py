import ast
import os
import sys

ROOT = os.path.expanduser("~/ELA-AV0.1")
SKIP = {"__pycache__", "_audit", ".git"}

def main():
    total_py = 0
    empty_py = 0
    syntax_errors = []
    rows = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in SKIP]
        for name in filenames:
            if not name.endswith(".py"):
                continue
            path = os.path.join(dirpath, name)
            total_py += 1
            size = os.path.getsize(path)
            if size == 0:
                empty_py += 1
            try:
                with open(path, "r", encoding="utf-8") as f:
                    ast.parse(f.read(), filename=path)
                state = "OK"
            except SyntaxError as exc:
                state = "SYNTAX_ERROR"
                syntax_errors.append((path, str(exc)))
            rows.append((os.path.relpath(path, ROOT), size, state))
    rows.sort()
    for rel, size, state in rows:
        print(f"{size:8d}  {state:12s}  {rel}")
    print("---")
    print(f"PYTHON_SUBOROV={total_py}")
    print(f"PRAZDNYCH_PY={empty_py}")
    print(f"SYNTAKTICKYCH_CHYB={len(syntax_errors)}")
    for path, err in syntax_errors:
        print(f"CHYBA: {path}: {err}")
    return 1 if syntax_errors else 0

if __name__ == "__main__":
    sys.exit(main())
