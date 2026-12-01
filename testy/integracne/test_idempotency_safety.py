from __future__ import annotations

import json
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from behove_prostredie.autonomny_beh import AutonomnyBeh, TrvalaFrontaUloh
from behove_prostredie.idempotency import IdempotencyCriticalError, IdempotencyJournal
from behove_prostredie.orchestrator import SystemELA
from jadro.spolocne.kontrakty import StavPoziadavky, VysledokSystemu


_REPO = Path(__file__).resolve().parents[2]


def _koren(tmp_path: Path) -> Path:
    root = tmp_path / "ela"
    (root / "konfiguracia").mkdir(parents=True)
    shutil.copy(_REPO / "konfiguracia" / "vychodzie_hodnoty.toml", root / "konfiguracia" / "vychodzie_hodnoty.toml")
    (root / "ulozisko" / "data").mkdir(parents=True)
    return root


def _call(system: SystemELA, key: str):
    return system.spracuj_pozadavku(
        "over idempotentne spracovanie",
        metadata={"idempotency_key": key},
    )


def test_presny_lookup_vrati_cache_aj_po_mnohych_inych_klucoch(tmp_path):
    root = _koren(tmp_path)
    system = SystemELA(koren=root, testovaci_rezim=True)
    calls = {"n": 0}
    original = system.executor.vykonaj

    def counted(*args, **kwargs):
        calls["n"] += 1
        return original(*args, **kwargs)

    system.executor.vykonaj = counted
    first = _call(system, "key-00")
    for i in range(1, 13):
        _call(system, f"key-{i:02d}")
    repeated = _call(system, "key-00")

    assert first.uspesna is True
    assert repeated.metadata["idempotentne_z_cache"] is True
    assert repeated.identifikator_pozadavky == first.identifikator_pozadavky
    assert calls["n"] == 13


def test_legacy_cache_sa_migruje_bez_opakovania_ucinku(tmp_path):
    root = _koren(tmp_path)
    system = SystemELA(koren=root, testovaci_rezim=True)
    calls = {"n": 0}
    original = system.executor.vykonaj

    def counted(*args, **kwargs):
        calls["n"] += 1
        return original(*args, **kwargs)

    system.executor.vykonaj = counted
    key = "legacy-result"
    first = _call(system, key)
    journal = IdempotencyJournal(root / "ulozisko" / "data" / "idempotency_test")
    journal_path, _ = journal._cesty(key)
    journal_path.unlink()  # iba tmp_path: simuluje aktualizáciu zo starého formátu

    migrated = _call(system, key)

    assert migrated.metadata["idempotentne_z_cache"] is True
    assert migrated.identifikator_pozadavky == first.identifikator_pozadavky
    assert journal.nacitaj(key)["migrated_from_legacy"] is True
    assert calls["n"] == 1


@pytest.mark.parametrize("memory_state", ["vypnuta", "degradovana"])
def test_idempotencia_nezavisi_od_vypnutej_alebo_degradovanej_semantickej_pamate(tmp_path, memory_state):
    root = _koren(tmp_path)
    system = SystemELA(koren=root, testovaci_rezim=True)
    system.pamat_povolena = memory_state != "vypnuta"
    system.pamat.dlhodoba_povolena = memory_state != "vypnuta"
    system.pamat.dlhodoba_stav = memory_state
    calls = {"n": 0}
    original = system.executor.vykonaj

    def counted(*args, **kwargs):
        calls["n"] += 1
        return original(*args, **kwargs)

    system.executor.vykonaj = counted
    assert _call(system, "memory-off").uspesna is True
    assert _call(system, "memory-off").metadata["idempotentne_z_cache"] is True
    assert calls["n"] == 1


def test_lookup_failure_fail_closed_pred_vykonanim(tmp_path, monkeypatch):
    system = SystemELA(koren=_koren(tmp_path), testovaci_rezim=True)
    calls = {"n": 0}
    original = system.executor.vykonaj

    def counted(*args, **kwargs):
        calls["n"] += 1
        return original(*args, **kwargs)

    system.executor.vykonaj = counted
    monkeypatch.setattr(IdempotencyJournal, "nacitaj", lambda *a, **k: (_ for _ in ()).throw(OSError("journal unreadable")))
    with pytest.raises(IdempotencyCriticalError):
        _call(system, "lookup-fails")
    assert calls["n"] == 0


def test_legacy_lookup_failure_fail_closed_pred_vykonanim(tmp_path, monkeypatch):
    system = SystemELA(koren=_koren(tmp_path), testovaci_rezim=True)
    calls = {"n": 0}
    original = system.executor.vykonaj

    def counted(*args, **kwargs):
        calls["n"] += 1
        return original(*args, **kwargs)

    system.executor.vykonaj = counted
    monkeypatch.setattr(
        system.pamat.dlhodoba,
        "vyhladaj_idempotentny_vysledok",
        lambda *a, **k: (_ for _ in ()).throw(OSError("legacy store unreadable")),
    )
    with pytest.raises(IdempotencyCriticalError, match="Legacy idempotency lookup zlyhal"):
        _call(system, "legacy-lookup-fails")
    assert calls["n"] == 0


def test_chyba_zapisu_rezervacie_zastavi_spracovanie_pred_vykonanim(tmp_path, monkeypatch):
    system = SystemELA(koren=_koren(tmp_path), testovaci_rezim=True)
    calls = {"n": 0}
    original = system.executor.vykonaj

    def counted(*args, **kwargs):
        calls["n"] += 1
        return original(*args, **kwargs)

    system.executor.vykonaj = counted
    monkeypatch.setattr(IdempotencyJournal, "_zapis", lambda *a, **k: (_ for _ in ()).throw(OSError("disk full")))

    with pytest.raises(IdempotencyCriticalError):
        _call(system, "reservation-write-fails")
    assert calls["n"] == 0


def test_neurcity_processing_po_pade_sa_fail_closed_blokuje_opakovanie(tmp_path):
    root = _koren(tmp_path)
    system = SystemELA(koren=root, testovaci_rezim=True)
    journal = IdempotencyJournal(root / "ulozisko" / "data" / "idempotency_test")
    key = "crash-after-side-effect-before-result"
    with journal.zamkni(key):
        journal.rezervuj(key, "simulated-crashed-owner")

    calls = {"n": 0}
    original = system.executor.vykonaj

    def counted(*args, **kwargs):
        calls["n"] += 1
        return original(*args, **kwargs)

    system.executor.vykonaj = counted
    with pytest.raises(IdempotencyCriticalError, match="neurčitom stave"):
        _call(system, key)
    assert calls["n"] == 0


def test_zlyhanie_dokoncenia_po_spracovani_nepovoli_duplicitny_ucinok(tmp_path, monkeypatch):
    system = SystemELA(koren=_koren(tmp_path), testovaci_rezim=True)
    calls = {"n": 0}
    original = system.executor.vykonaj

    def counted(*args, **kwargs):
        calls["n"] += 1
        return original(*args, **kwargs)

    system.executor.vykonaj = counted
    original_write = IdempotencyJournal._zapis
    writes = {"n": 0}

    def drop_completed_write(self, path, value):
        writes["n"] += 1
        if value.get("state") == "completed":
            return None
        return original_write(self, path, value)

    monkeypatch.setattr(IdempotencyJournal, "_zapis", drop_completed_write)

    with pytest.raises(IdempotencyCriticalError):
        _call(system, "completion-write-fails")
    with pytest.raises(IdempotencyCriticalError):
        _call(system, "completion-write-fails")
    assert calls["n"] == 1
    assert writes["n"] == 2


def test_dva_systemove_procesy_serializuju_rovnaky_kluc(tmp_path):
    root = _koren(tmp_path)
    systems = [SystemELA(koren=root, testovaci_rezim=True) for _ in range(2)]
    count = {"n": 0}
    count_lock = threading.Lock()
    results = []
    errors = []

    for system in systems:
        original = system.executor.vykonaj

        def counted(*args, _original=original, **kwargs):
            with count_lock:
                count["n"] += 1
            time.sleep(0.03)
            return _original(*args, **kwargs)

        system.executor.vykonaj = counted

    def run(system):
        try:
            results.append(_call(system, "same-key-two-instances"))
        except Exception as exc:  # test thread must report failures to the main thread
            errors.append(exc)

    threads = [threading.Thread(target=run, args=(s,)) for s in systems]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)

    assert not errors
    assert all(not thread.is_alive() for thread in threads)
    assert len(results) == 2
    assert sum(bool(r.metadata.get("idempotentne_z_cache")) for r in results) == 1
    assert count["n"] == 1


def test_dva_samostatne_procesy_vykonaju_rovnaky_kluc_len_jedenkrat(tmp_path):
    root = _koren(tmp_path)
    marker = tmp_path / "side-effects.txt"
    script = r'''
import sys
from pathlib import Path
from behove_prostredie.orchestrator import SystemELA
root = Path(sys.argv[1])
marker = Path(sys.argv[2])
system = SystemELA(koren=root, testovaci_rezim=True)
original = system.executor.vykonaj
def mark(*args, **kwargs):
    with marker.open("a", encoding="utf-8") as f:
        f.write("effect\n")
        f.flush()
    return original(*args, **kwargs)
system.executor.vykonaj = mark
result = system.spracuj_pozadavku("cross process", metadata={"idempotency_key": "same-key"})
print("CACHE" if result.metadata.get("idempotentne_z_cache") else "FRESH")
'''
    processes = [
        subprocess.Popen(
            [sys.executable, "-c", script, str(root), str(marker)],
            cwd=str(_REPO),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        for _ in range(2)
    ]
    outputs = [process.communicate(timeout=30) for process in processes]

    assert all(process.returncode == 0 for process in processes), outputs
    assert sorted(stdout.strip() for stdout, _ in outputs) == ["CACHE", "FRESH"]
    assert marker.read_text(encoding="utf-8").splitlines() == ["effect"]


def test_expirnuty_lease_nemoze_potvrdit_ulohu(tmp_path):
    queue_path = tmp_path / "queue.json"
    queue = TrvalaFrontaUloh(queue_path, default_lease_s=30)
    queue.pridaj("task", uloha_id="task-1")
    task = queue.rezervuj_dalsiu("worker-1", lease_s=30)
    assert task is not None

    data = json.loads(queue_path.read_text(encoding="utf-8"))
    data["ulohy"][0]["lease_do"] = "2000-01-01T00:00:00+00:00"
    queue_path.write_text(json.dumps(data), encoding="utf-8")

    assert queue.potvrd("task-1", vlastnik="worker-1", lease_token=task.lease_token, vysledok={"ok": True}) is False
    assert TrvalaFrontaUloh(queue_path).stav()["dokoncene"] == 0


def test_kriticka_idempotency_chyba_neackne_ulohu(tmp_path):
    queue_path = tmp_path / "queue.json"
    queue = TrvalaFrontaUloh(queue_path)
    queue.pridaj("task", uloha_id="critical-task")

    class FailingSystem:
        def spracuj_pozadavku(self, *args, **kwargs):
            raise IdempotencyCriticalError("journal unavailable")

    state = AutonomnyBeh(FailingSystem(), fronta_cesta=queue_path, worker_id="worker-critical").spust(max_iteracii=1)
    status = TrvalaFrontaUloh(queue_path).stav()
    assert state.chyba and "journal unavailable" in state.chyba
    assert status["dokoncene"] == 0
    assert status["zlyhala"] == 1
    assert status["spracovava_sa"] == 0


def test_neuspesny_ack_neoznaci_ulohu_ako_dokoncenu_v_checkpointe(tmp_path, monkeypatch):
    queue_path = tmp_path / "queue.json"
    checkpoint_path = tmp_path / "checkpoint.json"
    TrvalaFrontaUloh(queue_path).pridaj("task", uloha_id="ack-fails")

    class SuccessfulSystem:
        def spracuj_pozadavku(self, *args, **kwargs):
            return VysledokSystemu(
                identifikator_pozadavky="req-ack-fails",
                stav=StavPoziadavky.DOKONCENA.value,
                odpoved="done",
                uspesna=True,
            )

    worker = AutonomnyBeh(
        SuccessfulSystem(), checkpoint_cesta=checkpoint_path,
        fronta_cesta=queue_path, worker_id="worker-ack",
    )
    monkeypatch.setattr(worker.fronta, "potvrd", lambda *args, **kwargs: False)
    state = worker.spust(max_iteracii=1)

    checkpoint = json.loads(checkpoint_path.read_text(encoding="utf-8"))
    status = TrvalaFrontaUloh(queue_path).stav()
    assert "ACK odmietnutý" in state.chyba
    assert "ack-fails" not in checkpoint["dokoncene_ulohy_ids"]
    assert status["dokoncene"] == 0


def test_pad_po_ack_pred_checkpointom_sa_obnovi_z_fronty_bez_duplicitneho_ucinku(tmp_path):
    root = _koren(tmp_path)
    queue_path = tmp_path / "queue-crash.json"
    checkpoint_path = tmp_path / "checkpoint-crash.json"
    marker = tmp_path / "ack-side-effect.txt"
    TrvalaFrontaUloh(queue_path).pridaj("task", uloha_id="ack-crash")
    child = r'''
import os, signal, sys
from pathlib import Path
from behove_prostredie.autonomny_beh import AutonomnyBeh, TrvalaFrontaUloh
from behove_prostredie.orchestrator import SystemELA
root, queue, checkpoint, marker = map(Path, sys.argv[1:])
system = SystemELA(koren=root, testovaci_rezim=True)
original_effect = system.executor.vykonaj
def mark_effect(*a, **k):
    with marker.open("a", encoding="utf-8") as f:
        f.write("effect\n"); f.flush(); os.fsync(f.fileno())
    return original_effect(*a, **k)
system.executor.vykonaj = mark_effect
original_ack = TrvalaFrontaUloh.potvrd
def ack_then_crash(self, *a, **k):
    acknowledged = original_ack(self, *a, **k)
    if acknowledged:
        os.kill(os.getpid(), signal.SIGKILL)
    return acknowledged
TrvalaFrontaUloh.potvrd = ack_then_crash
AutonomnyBeh(system, checkpoint_cesta=checkpoint, fronta_cesta=queue, worker_id="crash-after-ack").spust(max_iteracii=1)
'''
    process = subprocess.Popen(
        [sys.executable, "-c", child, str(root), str(queue_path), str(checkpoint_path), str(marker)],
        cwd=str(_REPO), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
    )
    stdout, stderr = process.communicate(timeout=30)
    assert process.returncode == -9, (stdout, stderr)
    status_after_crash = TrvalaFrontaUloh(queue_path).stav()
    assert status_after_crash["dokoncene"] == 1
    if checkpoint_path.exists():
        checkpoint = json.loads(checkpoint_path.read_text(encoding="utf-8"))
        assert "ack-crash" not in checkpoint.get("dokoncene_ulohy_ids", [])

    recovery = AutonomnyBeh(
        SystemELA(koren=root, testovaci_rezim=True),
        checkpoint_cesta=checkpoint_path, fronta_cesta=queue_path, worker_id="restart",
    ).spust(max_iteracii=1, obnov_z_checkpointu=True)
    assert recovery.chyba is None
    assert TrvalaFrontaUloh(queue_path).stav()["dokoncene"] == 1
    assert marker.read_text(encoding="utf-8").splitlines() == ["effect"]


def test_bezny_neuspesny_vysledok_zostava_bezny_a_cacheuje_sa(tmp_path, monkeypatch):
    system = SystemELA(koren=_koren(tmp_path), testovaci_rezim=True)
    failed = VysledokSystemu(
        identifikator_pozadavky="req-failed",
        stav=StavPoziadavky.CHYBA.value,
        odpoved="bežná chyba spracovania",
        uspesna=False,
        kod_chyby="VYKONANIE_NEUSPESNE",
    )
    calls = {"n": 0}

    def ordinary_failure(*args, **kwargs):
        calls["n"] += 1
        return failed

    monkeypatch.setattr(system, "_spracuj_pozadavku_internal", ordinary_failure)
    first = _call(system, "ordinary-failure")
    second = _call(system, "ordinary-failure")

    assert first.uspesna is False
    assert second.uspesna is False
    assert second.metadata["idempotentne_z_cache"] is True
    assert calls["n"] == 1
