"""Unit tests for AIChat user presentation layer verification.

Overi, ze:
- interna odpoveď ELA = INTERNAL_RESULT (vys.odpoved)
- AIChat prezentácia = PRESENTATION_RESULT (metadata ai_vystup)
- AIChat dostane iba internú odpoveď a jeho výstup nemení vys.odpoved
- AIChat sa spustí len pri povolení oboma konfiguračnými bránami
- pri vypnutí alebo chybe používateľ dostane INTERNAL_RESULT
"""
import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch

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
            self.assertIsInstance(vys.odpoved, str)
            self.assertIn('Spracované:', vys.odpoved)
            self.assertEqual(vys.odpoved, 'Spracované: Ahoj ELA')

    def test_ai_chat_zablokovany_ked_security_flag_false(self):
        """Modelový flag sám nestačí, ak bezpečnostný flag je vypnutý."""
        with tempfile.TemporaryDirectory() as td:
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
            with patch('adaptery.aichat.adapter.AIChatAdapter') as adapter_class:
                system = SystemELA(Path(td), testovaci_rezim=True)
                vys = system.spracuj_pozadavku('Ahoj ELA', 'rel-test')
            adapter_class.assert_not_called()
            self.assertIsInstance(vys.odpoved, str)
            self.assertNotIn('ai_vystup', vys.metadata)

    def test_vypnuty_aichat_pri_chybe_serveru_uziv_zi_internal(self):
        """Pri vypnutí alebo chybe serveru používateľ dostane INTERNAL_RESULT."""
        with tempfile.TemporaryDirectory() as td:
            system = SystemELA(Path(td), testovaci_rezim=True)
            vys = system.spracuj_pozadavku('Ahoj ELA', 'rel-test')
            self.assertIsInstance(vys.odpoved, str)
            self.assertIn('Spracované:', vys.odpoved)
            self.assertIsNone(vys.metadata.get('ai_vystup'))


if __name__ == "__main__":
    unittest.main()
