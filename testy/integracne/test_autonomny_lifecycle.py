from behove_prostredie.autonomny_beh import AutonomnyBeh, TrvalaFrontaUloh
from behove_prostredie.orchestrator import SystemELA


def test_opakovane_zlyhanie_ma_konecny_pocet_pokusov_a_dead_letter(tmp_path):
    queue_path = tmp_path / "autonomny" / "fronta.json"
    queue = TrvalaFrontaUloh(queue_path)
    queue.pridaj("dočasne nedostupná práca", uloha_id="retry-limited")

    class FailingSystem:
        calls = 0

        def spracuj_pozadavku(self, *args, **kwargs):
            self.calls += 1
            raise RuntimeError("dočasná chyba")

    system = FailingSystem()
    for attempt in range(1, 4):
        state = AutonomnyBeh(
            system,
            fronta_cesta=queue_path,
            worker_id=f"worker-{attempt}",
        ).spust(max_iteracii=1)
        assert state.chyba and "dočasná chyba" in state.chyba
        status = TrvalaFrontaUloh(queue_path).stav()
        if attempt < 3:
            assert status["caka"] == 1
            assert status["zlyhala"] == 0
        else:
            assert status["caka"] == 0
            assert status["zlyhala"] == 1

    AutonomnyBeh(system, fronta_cesta=queue_path, worker_id="worker-after-dead-letter").spust(max_iteracii=1)
    assert system.calls == 3
    assert TrvalaFrontaUloh(queue_path).stav()["zlyhala"] == 1


def test_nudzove_zastavenie_nerezervuje_ani_nestrati_ulozenu_ulohu(tmp_path):
    queue_path = tmp_path / "autonomny" / "fronta.json"
    queue = TrvalaFrontaUloh(queue_path)
    queue.pridaj("bezpečne čakajúca úloha", uloha_id="emergency-pending")
    system = SystemELA(koren=tmp_path, testovaci_rezim=True)
    system.bezpecnost.aktivuj_nudzove_zastavenie("lifecycle test")

    state = AutonomnyBeh(
        system,
        fronta_cesta=queue_path,
        worker_id="worker-emergency",
    ).spust(max_iteracii=5)

    status = TrvalaFrontaUloh(queue_path).stav()
    assert state.iteracia == 0
    assert status["caka"] == 1
    assert status["spracovava_sa"] == 0
    assert status["dokoncene"] == 0
