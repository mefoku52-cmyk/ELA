import sys
sys.path.insert(0, '.')

from vstupny_bod import vytvor_system, vytvor_api
import tempfile
from pathlib import Path

tmpdir = Path(tempfile.mkdtemp(prefix='ela_'))
(tmpdir / 'ulozisko' / 'data').mkdir(parents=True, exist_ok=True)

system = vytvor_system(testovaci_rezim=True, koren=tmpdir)
api = vytvor_api(system)
r = api._spracuj('Ahoj ELA', 'test', extra={'typ_vstupu': 'text'})
print(f"Full response keys: {list(r.keys())}")
print(f"uspesna: {r.get('uspesna')}")
print(f"stav: {r.get('stav')}")
print(f"chyba: {r.get('chyba')}")
PYEOF