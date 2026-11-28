import sys
sys.path.insert(0, '.')

from vstupny_bod import vytvor_system, vytvar_api
import tempfile
from pathlib import Path

tmpdir = Path(tempfile.mkdtemp(prefix='ela_'))
(tmpdir / 'ulozisko' / 'data').mkdir(parents=True, exist_ok=True)

system = vytvor_system(testovaci_rezim=True, koren=tmpdir)
try:
    api = vytvar_api(system)
    r = api._spracuj('Ahoj ELA', 'test', extra={'typ_vstupu': 'text'})
    print(f"Response: {r}")
except Exception as e:
    print(f"Error: {e}")
PYEOF