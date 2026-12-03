"""Guardrail: samotné ID temporal/spatial predikcie nie je plánovací dôkaz."""

from jadro.rozhodovanie.rozhodovac import RozhodovaciMechanizmus


def test_neovereny_temporal_spatial_kontext_nemeni_bezpecny_plan():
    planner = RozhodovaciMechanizmus()
    bez_dokazu = planner.vytvor_plan("Spracovať požiadavku", "testovací vstup")
    iba_id_predikcie = planner.vytvor_plan(
        "Spracovať požiadavku",
        "testovací vstup",
        {
            "temporal_spatial": {
                "temporal_id": "event-1",
                "spatial_id": "object-1",
                "prediction_id": "prediction-1",
                "stav_overenia": "čaká_na_pozorovanie",
                "istota": 0.5,
            }
        },
    )

    navrh_bez_dokazu = bez_dokazu.navrhy_akcii[0]
    navrh_s_id = iba_id_predikcie.navrhy_akcii[0]
    assert bez_dokazu.validny and iba_id_predikcie.validny
    assert bez_dokazu.plan == iba_id_predikcie.plan
    assert navrh_bez_dokazu.typ_akcie == navrh_s_id.typ_akcie == "citanie"
    assert navrh_bez_dokazu.parametre["rezim_odpovede"] == navrh_s_id.parametre["rezim_odpovede"] == "normalny"
    assert navrh_bez_dokazu.riziko == navrh_s_id.riziko == "nizke"
    assert navrh_bez_dokazu.vyzaduje_schvalenie == navrh_s_id.vyzaduje_schvalenie
    assert navrh_s_id.vyzaduje_schvalenie is False
