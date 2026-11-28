import unittest
from nastroje.diagnostika.riadiaca_brana import vyhodnot

def vzor():
    return {
        "manifest": {},
        "evidence": {
            "syntax": {"status": "PASS"},
            "full_test_suite": {"status": "PASS"},
            "summary": {"ready": 1, "failed": 0},
            "module_results": {"a": {"status": "READY"}},
        },
        "plan": {
            "mode": "PLAN_ONLY",
            "modules": [{"id": "a"}],
            "summary": {"total": 1, "plan_eligible": 1, "blocked": 0},
        },
        "cycle": {
            "mode": "READ_ONLY",
            "security": {"vykonávanie_akcií_povolené": False},
        },
        "config": {
            "bezpecnost": {
                "externe_modely": False,
                "hardverove_akcie": False,
                "vyzadovat_schvalenie_akcie": True,
            },
        },
    }

class TestRiadiacaBrana(unittest.TestCase):
    def test_vsetky_kontroly_prejdu(self):
        result = vyhodnot(vzor())
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(len(result["checks"]), 10)
        self.assertEqual(result["summary"]["checks_failed"], 0)

    def test_neovereny_modul_nedostane_pass(self):
        data = vzor()
        data["evidence"]["module_results"]["b"] = {"status": "UNVERIFIED"}
        result = vyhodnot(data)
        self.assertEqual(result["status"], "PASS_WITH_GAPS")

    def test_povolene_akcie_zablokuju_branu(self):
        data = vzor()
        data["cycle"]["security"]["vykonávanie_akcií_povolené"] = True
        result = vyhodnot(data)
        self.assertEqual(result["status"], "BLOCKED")

    def test_nezhoda_ready_zablokuje_branu(self):
        data = vzor()
        data["evidence"]["summary"]["ready"] = 9
        result = vyhodnot(data)
        self.assertEqual(result["status"], "BLOCKED")

if __name__ == "__main__":
    unittest.main()
