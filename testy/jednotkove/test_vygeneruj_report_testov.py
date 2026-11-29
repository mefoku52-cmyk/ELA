from nastroje.generovanie_reportov.vygeneruj_report_testov import parsuj_suhrn


def test_parsuj_suhrn_normalny():
    s = parsuj_suhrn("collected 10 items\n10 passed in 0.12s", navratovy_kod=0)
    assert s["passed"] == 10
    assert s["failed"] == 0
    assert s["nekompletne"] is False


def test_parsuj_suhrn_exit_kod_zlyhania_autoritativny():
    s = parsuj_suhrn("nejaky nekompletny vystup", navratovy_kod=1)
    assert s["nekompletne"] is True
    assert s["passed"] == 0
    assert "exit_code=1" in str(s["suhrn_riadok"])


def test_parsuj_suhrn_fallback_len_pri_exit_0():
    s = parsuj_suhrn("testy/a.py: 3\ntesty/b.py: 2\n", navratovy_kod=0)
    assert s["collected"] == 5
    assert s["passed"] == 5
    assert s["odvodene"] is True
    assert s["nekompletne"] is False


def test_parsuj_suhrn_neodvodzuje_pri_neuspechu():
    s = parsuj_suhrn("testy/a.py: 3\ntesty/b.py: 2\n", navratovy_kod=2)
    assert s["collected"] == 5
    assert s["passed"] == 0
    assert s["nekompletne"] is True


def test_parsuj_suhrn_exit_0_bez_poctov_a_collected_je_nekompletny():
    s = parsuj_suhrn("nezrozumitelny vystup bez summary", navratovy_kod=0)
    assert s["passed"] == 0
    assert s["failed"] == 0
    assert s["errors"] == 0
    assert s["collected"] == 0
    assert s["odvodene"] is False
    assert s["nekompletne"] is True
    assert "neúplný" in str(s["suhrn_riadok"]).lower() or "nekompletn" in str(s["suhrn_riadok"]).lower()
