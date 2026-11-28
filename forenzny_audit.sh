#!/data/data/com.termux/files/usr/bin/bash
set -uo pipefail

PROJECT="$HOME/ELA-AV0.1"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
OUT="$HOME/storage/shared/ELA-AV0.1_FORENZNY_AUDIT_${TIMESTAMP}.txt"
mkdir -p "$(dirname "$OUT")" 2>/dev/null || OUT="$HOME/ELA-AV0.1_FORENZNY_AUDIT_${TIMESTAMP}.txt"

exec > >(tee "$OUT") 2>&1

echo "================================================================================"
echo "ELA-AV0.1 FORENZNÝ INVESTIGATÍVNY AUDIT / DUMP"
echo "Čas: $(date -Iseconds)"
echo "Projekt: $PROJECT"
echo "================================================================================"
echo

echo "=== A. SYSTÉMOVÉ INFO ==="
date -Iseconds
uname -a
python3 --version
python3 -c "import sys; print(sys.version); print(sys.executable); print(sys.path)"
echo "whoami: $(whoami)"
echo "pwd: $(pwd)"
echo "HOME=$HOME"
echo "TERMUX_VERSION=$(termux-info 2>/dev/null | head -5 || echo 'N/A')"
echo

echo "=== B. PROJEKT – EXISTENCIA A VEĽKOSŤ ==="
if [ ! -d "$PROJECT" ]; then
  echo "FATAL: Projekt neexistuje: $PROJECT"
  exit 1
fi
du -sh "$PROJECT" 2>/dev/null || true
echo "Počet súborov:"
find "$PROJECT" -type f | wc -l
echo "Počet .py súborov:"
find "$PROJECT" -type f -name "*.py" | wc -l
echo "Počet .pyc súborov:"
find "$PROJECT" -type f -name "*.pyc" | wc -l
echo

echo "=== C. KOMPLETNÝ STROM PROJEKTU (hĺbka 4) ==="
find "$PROJECT" -maxdepth 4 \( -type d -o -type f \) | sort
echo

echo "=== D. VŠETKY .py SÚBORY – VEĽKOSŤ + SHA256 ==="
find "$PROJECT" -type f -name "*.py" -print0 | sort -z | while IFS= read -r -d '' f; do
  size=$(stat -c%s "$f" 2>/dev/null || echo "?")
  hash=$(sha256sum "$f" 2>/dev/null | cut -d' ' -f1 || echo "ERR")
  rel="${f#$PROJECT/}"
  printf "%-70s %8s B  %s\n" "$rel" "$size" "$hash"
done
echo

echo "=== E. VŠETKY .pyc SÚBORY – VEĽKOSŤ + SHA256 + HEADER ==="
find "$PROJECT" -type f -name "*.pyc" -print0 | sort -z | while IFS= read -r -d '' f; do
  size=$(stat -c%s "$f" 2>/dev/null || echo "?")
  hash=$(sha256sum "$f" 2>/dev/null | cut -d' ' -f1 || echo "ERR")
  rel="${f#$PROJECT/}"
  header=$(xxd -l 16 -p "$f" 2>/dev/null || od -A x -N 16 "$f" 2>/dev/null | head -1 || echo "N/A")
  printf "%-70s %8s B  %s  header=%s\n" "$rel" "$size" "$hash" "$header"
done
echo

echo "=== F. KRITICKÉ SÚBORY – DETAILNÝ DUMP ==="
CRITICAL=(
  "behove_prostredie/orchestrator.py"
  "behove_prostredie/__pycache__/orchestrator.cpython-314.pyc"
  ".backup/orchestrator.pyc"
  ".backup/orchestrator_poškodeny.py"
  "vstupny_bod.py"
  "behove_prostredie/most.py"
  "riadiaci_beh.py"
  "riadiaci_beh.py.bak_pred_integraciou"
  "dokumentacia/orchestrator_integrity.json"
)

for rel in "${CRITICAL[@]}"; do
  full="$PROJECT/$rel"
  echo "----- $rel -----"
  if [ -f "$full" ]; then
    size=$(stat -c%s "$full" 2>/dev/null || echo "?")
    hash=$(sha256sum "$full" 2>/dev/null | cut -d' ' -f1)
    echo "VEĽKOSŤ: $size B"
    echo "SHA256: $hash"
    echo "PRVÝCH 200 ZNAKOV / HEX:"
    if [[ "$rel" == *.pyc ]]; then
      xxd -l 64 "$full" 2>/dev/null || od -A x -N 64 "$full" 2>/dev/null || echo "xxd/od chýba"
    else
      head -c 300 "$full" | cat -A
      echo
    fi
    if [ "$size" -lt 100 ] && [[ "$rel" == *orchestrator.py ]]; then
      echo "!!! PODOZRENIE NA POŠKODENIE – CELÝ OBSAH:"
      cat "$full"
    fi
  else
    echo "SÚBOR NEEXISTUJE"
  fi
  echo
done

echo "=== G. BYTECODE ANALÝZA orchestrator.cpython-314.pyc ==="
PYC="$PROJECT/behove_prostredie/__pycache__/orchestrator.cpython-314.pyc"
if [ -f "$PYC" ]; then
  python3 - << 'PY'
import marshal, dis, types, os, sys
pyc = os.path.expanduser("~/ELA-AV0.1/behove_prostredie/__pycache__/orchestrator.cpython-314.pyc")
try:
    with open(pyc, "rb") as f:
        data = f.read()
    print(f"Veľkosť súboru: {len(data)} B")
    print(f"Header (16B hex): {data[:16].hex()}")
    code = marshal.loads(data[16:])
    print(f"CodeType: {code}")
    print(f"co_filename: {code.co_filename}")
    print(f"co_name: {code.co_name}")
    print(f"co_names: {code.co_names}")
    print(f"co_varnames: {code.co_varnames}")
    print(f"co_consts (len={len(code.co_consts)}): {code.co_consts[:20]}...")
    print("\n=== dis.dis (celý) ===")
    dis.dis(code)
    print("\n=== Vnorené CodeType objekty ===")
    def walk(c, prefix=""):
        for const in c.co_consts:
            if isinstance(const, types.CodeType):
                print(f"{prefix}{const.co_name} (args={const.co_varnames[:const.co_argcount]})")
                walk(const, prefix + "  ")
    walk(code)
except Exception as e:
    import traceback
    print(f"CHYBA: {type(e).__name__}: {e}")
    traceback.print_exc()
PY
else
  echo "Bytecode súbor NENÁJDENÝ"
fi
echo

echo "=== H. POKUS O IMPORT A ZÁKLADNÝ BEH ==="
cd "$PROJECT" || exit 1
python3 - << 'PY'
import sys, traceback
sys.path.insert(0, ".")
try:
    from behove_prostredie.orchestrator import SystemELA, KontextBehu, VysledokSystemu
    print("IMPORT OK")
    print("SystemELA.__init__ signature:", SystemELA.__init__.__code__.co_varnames)
    print("spracuj_pozadavku signature:", SystemELA.spracuj_pozadavku.__code__.co_varnames)
    ela = SystemELA(testovaci_rezim=True)
    print("Inštancia vytvorená")
    vysl = ela.spracuj_pozadavku("Ahoj ELA, forenzný test", identifikator_relacie="forenz-audit")
    print(f"Výsledok typ: {type(vysl)}")
    print(f"uspesna={getattr(vysl, 'uspesna', 'N/A')}")
    print(f"stav={getattr(vysl, 'stav', 'N/A')}")
    print(f"dir(vysl): {[a for a in dir(vysl) if not a.startswith('_')]}")
except Exception as e:
    print(f"CHYBA PRI IMPORTE/BEHU: {type(e).__name__}: {e}")
    traceback.print_exc()
PY
echo

echo "=== I. ZÁVER ==="
echo "FORENZNÝ AUDIT UKONČENÝ"
echo "Výstupný súbor: $OUT"
ls -lh "$OUT" 2>/dev/null || true
