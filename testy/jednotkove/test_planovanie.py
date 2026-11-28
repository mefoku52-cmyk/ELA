"""Jednotkové testy plánovacieho jadra ELA-AV0.1."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from jadro.planovanie.model_planu import (
    Krok,
    Plan,
    validuj_plan,
)


class TestPlanovanie(unittest.TestCase):
    def test_platny_plan(self):
        plan = Plan(
            "Preskúmať hypotézu",
            (
                Krok("krok-1", "Zhromaždiť údaje"),
                Krok("krok-2", "Vyhodnotiť údaje", ("krok-1",)),
            ),
        )
        vysledok = validuj_plan(plan)
        self.assertTrue(vysledok.platny)
        self.assertEqual(vysledok.chyby, ())

    def test_prazdny_ciel(self):
        plan = Plan(" ", (Krok("krok-1", "Kontrola"),))
        self.assertFalse(validuj_plan(plan).platny)

    def test_plan_bez_krokov(self):
        self.assertFalse(validuj_plan(Plan("Cieľ", ())).platny)

    def test_duplicitne_identifikatory(self):
        plan = Plan(
            "Cieľ",
            (Krok("rovnaky", "Prvý"), Krok("rovnaky", "Druhý")),
        )
        vysledok = validuj_plan(plan)
        self.assertFalse(vysledok.platny)
        self.assertTrue(any("líšiť" in chyba for chyba in vysledok.chyby))

    def test_neexistujuca_zavislost(self):
        plan = Plan("Cieľ", (Krok("krok-1", "Práca", ("chyba",)),))
        vysledok = validuj_plan(plan)
        self.assertFalse(vysledok.platny)
        self.assertTrue(any("neexistujúcu závislosť" in chyba
                            for chyba in vysledok.chyby))

    def test_cyklus_zavislosti(self):
        plan = Plan(
            "Cieľ",
            (
                Krok("a", "Prvý krok", ("b",)),
                Krok("b", "Druhý krok", ("a",)),
            ),
        )
        vysledok = validuj_plan(plan)
        self.assertFalse(vysledok.platny)
        self.assertTrue(any("cyklus" in chyba for chyba in vysledok.chyby))

    def test_krok_nemoze_zavisiet_od_seba(self):
        plan = Plan("Cieľ", (Krok("a", "Krok", ("a",)),))
        self.assertFalse(validuj_plan(plan).platny)

    def test_neplatny_vstup(self):
        self.assertFalse(validuj_plan(None).platny)


if __name__ == "__main__":
    unittest.main(verbosity=2)
