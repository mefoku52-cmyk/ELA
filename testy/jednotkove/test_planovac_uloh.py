import unittest
from nastroje.diagnostika.planovac_uloh import planuj

class TestPlanovacUloh(unittest.TestCase):
    def test_plan_je_len_diagnosticky(self):
        result = planuj()
        self.assertEqual(result["mode"], "PLAN_ONLY")
        self.assertGreaterEqual(result["summary"]["total"], 0)
        self.assertEqual(
            result["summary"]["plan_eligible"] + result["summary"]["blocked"],
            result["summary"]["total"],
        )
        self.assertTrue(all(
            item["akcia"] == (
                "POVOLENÉ_DO_PLÁNU" if item["status"] == "READY" else "BLOKOVANÉ"
            )
            for item in result["modules"]
        ))

if __name__ == "__main__":
    unittest.main()
