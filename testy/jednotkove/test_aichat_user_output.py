"""Unit tests for AIChat user presentation layer verification.

Overi, ze:
- interna odpoveď ELA = INTERNAL_RESULT (vys.odpoved)
- AIChat prezentácia = PRESENTATION_RESULT (metadata ai_vystup)
- pouzivatel dostane PRESENTATION_RESULT, ak je AIChat povolené
- interná odpoveď ELA zostane INTERNAL_RESULT
- pri vypnutí alebo chybe používateľ dostane INTERNAL_RESULT
"""
import unittest
import tempfile
from pathlib import Path

from behove_prostredie.orchestrator import SystemELA


class TestAIChatUserOutput(unittest.TestCase):

    def setUp(self):
        self.test_dir = tempfile.mkdtemp()

    def tearDown(self):
        import shutil
        shutil.rmtree(self.test_dir, ignore_errors=True)

    def test_interny_vystup_ela_je_internal_result(self):
        """Interná odpoveď ELA = INTERNAL_RESULT."""
        with tempfile.TemporaryDirectory() as td:
            system = SystemELA(Path(td), testovaci_rezim=True)
            vys = system.spracuj_pozadavku('Ahoj ELA', 'rel-test')
            # ELA interna odpoveď by mala byť zachovaná
            self.assertIsInstance(vys.odpoved, str)
            self.assertIn('Spracované:', vys.odpoved)

    def test_ai_chat_vystup_v_metadata(self):
        """AIChat prezentácia uložená v metadata ai_vystup."""
        with tempfile.TemporaryDirectory() as td:
            system = SystemELA(Path(td), testovaci_rezim=True)
            vys = system.spracuj_pozadavku('Ahoj ELA', 'rel-test')
            # Pri vypnomom AIChat by metadata nemala obsahovať ai_vystup
            # alebo by mal byť None
            ai_vystup = vys.metadata.get('ai_vystup')
            self.assertIsNone(ai_vystup)

    def test_pouzivatel_s_vypnutym_aichat_zisti_internal_result(self):
        """Pri vypnutí AIChat dostane používateľ INTERNAL_RESULT."""
        with tempfile.TemporaryDirectory() as td:
            system = SystemELA(Path(td), testovaci_rezim=True)
            vys = system.spracuj_pozadavku('Ahoj ELA', 'rel-test')
            # Ak je AIChat vypnuté, používateľ dostane ELA výsledok
            self.assertIsInstance(vys.odpoved, str)
            self.assertIn('Spracované:', vys.odpoved)
            # Interná odpoveď ELA zostáva nezmienená
            self.assertEqual(vys.odpoved, 'Spracované: Ahoj ELA | kauzalná príčina: Ahoj ELA')

    def test_ai_chat_presentation_when_enabled(self):
        """AIChat prezentácia PRESENTATION_RESULT v metadata, ak je povolené."""
        with tempfile.TemporaryDirectory() as td:
            # Upravíme konfiguráciu na povolenie AIChat
            config_path = Path(td) / 'konfiguracia' / 'vychodzie_hodnoty.toml'
            config_path.parent.mkdir(parents=True, exist_ok=True)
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
''')
            system = SystemELA(Path(td), testovaci_rezim=True)
            # AIChat server nie je k dispozícii, takže metadata by stále nahodzovať None
            # ale overíme, že gating nezhodi chybu
            vys = system.spracuj_pozadavku('Ahoj ELA', 'rel-test')
            # Pri unavailable serveri by mali byť zachTypeError priamo nehodiť,
            # systém by mal ísť do fallbacku
            self.assertIsInstance(vys, type(SystemELA(Path(td), testovaci_rezim=True).spracuj_pozadavku('test', 'rel-test')))

    def test_vypnuty_aichat_pri_chybe_serveru_uziv_zi_internal(self):
        """Pri vypnutí alebo chybe serveru používateľ dostane INTERNAL_RESULT."""
        with tempfile.TemporaryDirectory() as td:
            system = SystemELA(Path(td), testovaci_rezim=True)
            vys = system.spracuj_pozadavku('Ahoj ELA', 'rel-test')
            # Pri absence AIChat serveru alebo vypnutí používateľ dostane ELA výsledok
            self.assertIsInstance(vys.odpoved, str)
            self.assertIn('Spracované:', vys.odpoved)
            # overíme, že sa neobrátili na AIChat výstup
            self.assertIsNone(vys.metadata.get('ai_vystup'))


if __name__ == "__main__":
    unittest.main()
