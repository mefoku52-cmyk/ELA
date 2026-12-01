from behove_prostredie.orchestrator import SystemELA
import tempfile
from pathlib import Path

with tempfile.TemporaryDirectory() as td:
    Path(td, 'konfiguracia').mkdir(parents=True, exist_ok=True)
    config_path = Path(td) / 'konfiguracia' / 'vychodzie_hodnoty.toml'
    config_path.write_text('''[projekt]
nazov = 'ELA-AV0.1'
verzia = '0.1'
stav = 'počiatočná štruktúra'

[bezpecnost]
externe_modely = false
hardverove_akcie = false
vyzadovat_schvalenie_akcie = true

[externy_model]
povoleny = true
model = 'default'
timeout_s = 15.0
max_vystup_znakov = 2000
base_url = 'http://127.0.0.1:18099/v1'
''')
    
    system = SystemELA(Path(td), testovaci_rezim=True)
    
    # Test 1: Simple result
    vys1 = system.spracuj_pozadavku('Testova veta pre live beh', 'rel-test-live-1')
    ai_vystup1 = vys1.metadata.get('ai_vystup')
    odpoved1 = vys1.odpoved
    
    # Test 2: Complex result
    vys2 = system.spracuj_pozadavku('Complex test sentence with multiple details and characteristics', 'rel-test-live-2')
    ai_vystup2 = vys2.metadata.get('ai_vystup')
    odpoved2 = vys2.odpoved
    
    # Test 3: Uncertainty result
    vys3 = system.spracuj_pozadavku 'Test s neistotou', 'rel-test-live-3')
    ai_vystup3 = vys3.metadata.get('ai_vystup')
    odpoved3 = vys3.odpoved
    
    # Test 4: Fallback (disable AIChat)
    Path(td, 'konfiguracia').mkdir(parents=True, exist_ok=True)
    config_path2 = Path(td) / 'konfiguracia' / 'vychodzie_hodnoty.toml'
    config_path2.write_text('''[projekt]
nazov = 'ELA-AV0.1'
verzia = '0.1'
stav = 'počiatočná štruktúra'

[bezpecnost]
externe_modely = false
hardverove_akcie = false
vyzadovat_schvalenie_akcie = true

[externy_model]
povoleny = false
model = 'default'
timeout_s = 15.0
max_vystup_znakov = 2000
''')
    system2 = SystemELA(Path(td), testovaci_rezim=True)
    vys4 = system2.spracuj_pozadavku 'Test na vypnutie', 'rel-test-live-4')
    ai_vystup4 = vys4.metadata.get('ai_vystup')
    odpoved4 = vys4.odpoved
    
    print('=== FINAL LIVE TEST ===')
    print('1. Simple result:')
    print('   Internal ELA:', repr(odpoved1))
    print('   AIChat presentation:', repr(ai_vystup1) if ai_vystup1 else 'None')
    print()
    print('2. Complex result:')
    print('   Internal ELA:', repr(odpoved2))
    print('   AIChat presentation:', repr(ai_vystup2) if ai_vystup2 else 'None')
    print()
    print('3. Uncertainty result:')
    print('   Internal ELA:', repr(odped3))
    print('   AIChat presentation:', repr(ai_vystup3) if ai_vystup3 else 'None')
    print()
    print('4. Fallback (AIChat disabled):')
    print('   Internal ELA:', repr(odped4))
    print('   AIChat presentation:', repr(ai_vystup4) if ai_vystup4 else 'None')
    print()
    print('=== OVERENENIE ===')
    print('AIChat prezentacia pre simple result:', ai_vystup1 is not None and ai_vystup1.strip())
    print('AIChat prezentacia pre complex result:', ai_vystup2 is not None and ai_vystup2.strip())
    print('AIChat prezentacia pre uncertainty result:', ai_vystup3 is not None and ai_vystup3.strip())
    print('Fallback pracuje:', ai_vystup4 is None or not ai_vystup4.strip())
    print('Interný výsledok ELA zachraneny pri všetbe:', all([odpoved1, odpoved2, odpoved3, odpoved4]))
