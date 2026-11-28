from jadro.spolocne.udalosti import SberacUdalosti


def test_chyba_odberatela_sa_eviduje_a_neprerusi_zapis():
    s = SberacUdalosti()
    prijate = []

    def zly(_):
        raise RuntimeError("zly odberatel")

    s.odoberaj(zly)
    s.odoberaj(prijate.append)
    u = s.zapis("test.typ", "test")
    assert u in s.udalosti
    assert prijate == [u]
    assert s.chyby_odberatelov == ["RuntimeError: zly odberatel"]


def test_bez_chyby_je_zoznam_prazdny():
    s = SberacUdalosti()
    s.odoberaj(lambda _: None)
    s.zapis("a", "b")
    assert s.chyby_odberatelov == []
