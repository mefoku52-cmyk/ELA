from ucenie.vyhodnotenie.vyhodnotenie import Vyhodnotovac


def test_vysoky_pomer_krokov_neznamena_overene_splnenie_ciela():
    result = Vyhodnotovac().vyhodnot(10, 10, vykonanie_uspesne=True)

    assert result.uspesnost is True
    assert result.metriky["uspesnost_spracovania"] is True
    assert result.stav_ciela == "neoverene"
    assert result.zdroj_overenia_ciela is None
    assert result.metriky["stav_ciela"] == "neoverene"


def test_ciel_sa_potvrdi_len_s_explicitnym_vysledkom_a_zdrojom():
    evaluator = Vyhodnotovac()
    verified = evaluator.vyhodnot(
        8,
        10,
        vykonanie_uspesne=True,
        overenie_ciela=True,
        zdroj_overenia_ciela="testovany_postcondition",
    )
    rejected = evaluator.vyhodnot(
        8,
        10,
        vykonanie_uspesne=True,
        overenie_ciela=False,
        zdroj_overenia_ciela="nezavisla_kontrola",
    )
    without_source = evaluator.vyhodnot(
        8,
        10,
        vykonanie_uspesne=True,
        overenie_ciela=True,
        zdroj_overenia_ciela="  ",
    )

    assert verified.stav_ciela == "splnene"
    assert verified.zdroj_overenia_ciela == "testovany_postcondition"
    assert rejected.stav_ciela == "nesplnene"
    assert rejected.zdroj_overenia_ciela == "nezavisla_kontrola"
    assert without_source.stav_ciela == "neoverene"
    assert without_source.zdroj_overenia_ciela is None


def test_neuspesne_vykonanie_prebije_vysoky_pomer_krokov():
    result = Vyhodnotovac().vyhodnot(10, 10, vykonanie_uspesne=False)

    assert result.uspesnost is False
    assert result.metriky["uspesnost_spracovania"] is False
    assert result.stav_ciela == "neoverene"


def test_spatna_vazba_ma_vysledok_a_zdroj_overenia_vlastnym_polom():
    positive = Vyhodnotovac().vyhodnot_spatnu_vazbu("pozitivne", ciel_obsah="cieľ")
    neutral = Vyhodnotovac().vyhodnot_spatnu_vazbu("neutralne", ciel_obsah="cieľ")

    assert positive.stav_ciela == "splnene"
    assert positive.zdroj_overenia_ciela == "spatna_vazba_pouzivatela"
    assert neutral.stav_ciela == "neoverene"
    assert neutral.zdroj_overenia_ciela is None


def test_doplnkove_metriky_nemozu_prepisat_vypocitany_vysledok():
    result = Vyhodnotovac().vyhodnot(
        10,
        10,
        vykonanie_uspesne=True,
        uspesnost_spracovania=False,
        stav_ciela="splnene",
        zdroj_overenia_ciela="podvrhnuty_zdroj",
    )

    assert result.uspesnost is True
    assert result.metriky["uspesnost_spracovania"] is True
    assert result.stav_ciela == "neoverene"
    assert result.zdroj_overenia_ciela is None
    assert result.metriky["stav_ciela"] == "neoverene"
    assert result.metriky["zdroj_overenia_ciela"] is None
