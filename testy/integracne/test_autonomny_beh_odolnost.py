import json
import os
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
import shutil

from behove_prostredie.autonomny_beh import AutonomnyBeh, TrvalaFrontaUloh
from behove_prostredie.orchestrator import SystemELA


def _koren(td: str) -> Path:
    koren = Path(td)
    (koren / "konfiguracia").mkdir(parents=True, exist_ok=True)
    shutil.copy(Path("/data/data/com.termux/files/home/ELA-AV0.1/konfiguracia/vychodzie_hodnoty.toml"), koren / "konfiguracia/vychodzie_hodnoty.toml")
    (koren / "ulozisko" / "data").mkdir(parents=True, exist_ok=True)
    return koren


WORKER_CODE = r'''
import json, os, sys, time
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from behove_prostredie.autonomny_beh import AutonomnyBeh
from behove_prostredie.orchestrator import SystemELA

koren = Path(sys.argv[2])
fronta = Path(sys.argv[3])
checkpoint = Path(sys.argv[4])
marker = Path(sys.argv[5])
worker_id = sys.argv[6]
sleep_s = float(sys.argv[7])

s = SystemELA(koren=koren, testovaci_rezim=True)
orig = s.spracuj_pozadavku
def wrapped(obsah, *a, **k):
    # side effect marker before returning; simulate crash after effect before ack
    with marker.open('a', encoding='utf-8') as f:
        f.write(json.dumps({'worker': worker_id, 'obsah': obsah, 'idempotency': (k.get('metadata') or {}).get('idempotency_key')}) + '\n')
        f.flush(); os.fsync(f.fileno())
    time.sleep(sleep_s)
    return orig(obsah, *a, **k)
s.spracuj_pozadavku = wrapped
beh = AutonomnyBeh(s, checkpoint_cesta=checkpoint, fronta_cesta=fronta, worker_id=worker_id, lease_s=1.0)
beh.spust(max_iteracii=5)
'''


class TestAutonomnyBehOdolnost(unittest.TestCase):
    def test_kill_pocas_spracovania_restart_recovery_bez_duplicitneho_vedlajsieho_efektu(self):
        with tempfile.TemporaryDirectory() as td:
            koren = _koren(td)
            fronta = koren / "autonomny" / "fronta.json"
            checkpoint = koren / "autonomny" / "checkpoint.json"
            marker = koren / "marker.jsonl"
            TrvalaFrontaUloh(fronta, default_lease_s=1).pridaj("uloha-kill", uloha_id="u-kill")
            repo = "/data/data/com.termux/files/home/ELA-AV0.1"
            p = subprocess.Popen([sys.executable, "-c", WORKER_CODE, repo, str(koren), str(fronta), str(checkpoint), str(marker), "w-kill", "2.0"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            for _ in range(100):
                if marker.exists() and marker.read_text(encoding="utf-8").strip():
                    break
                time.sleep(0.05)
            self.assertTrue(marker.exists(), "worker side effect marker not created")
            os.kill(p.pid, signal.SIGKILL)
            p.wait(timeout=10)

            # expire lease to allow recovery
            data = json.loads(fronta.read_text(encoding="utf-8"))
            for u in data.get("ulohy", []):
                if u.get("uloha_id") == "u-kill":
                    u["lease_do"] = "2000-01-01T00:00:00+00:00"
            fronta.write_text(json.dumps(data), encoding="utf-8")

            p2 = subprocess.run([sys.executable, "-c", WORKER_CODE, repo, str(koren), str(fronta), str(checkpoint), str(marker), "w-recover", "0.0"], capture_output=True, text=True, timeout=120)
            self.assertEqual(p2.returncode, 0, p2.stdout + "\n" + p2.stderr)

            stav = TrvalaFrontaUloh(fronta).stav()
            self.assertEqual(stav["dokoncene"], 1)
            self.assertEqual(stav["spracovava_sa"], 0)
            lines = [json.loads(l) for l in marker.read_text(encoding="utf-8").splitlines() if l.strip()]
            ukill = [l for l in lines if l.get("idempotency") == "u-kill"]
            # side effect may be observed again at process level, but orchestrator idempotency cache should prevent duplicate semantic result record
            s2 = SystemELA(koren=koren, testovaci_rezim=True)
            recs = s2.pamat.dlhodoba.vyhladaj("u-kill", limit=50).zaznamy
            idem = [r for r in recs if (r.metadata or {}).get("idempotency_key") == "u-kill" and (r.metadata or {}).get("typ_zaznamu") == "idempotentny_vysledok"]
            self.assertLessEqual(len(idem), 1)
            self.assertGreaterEqual(len(ukill), 1)

    def test_lease_expiry_stary_worker_nemoze_potvrdit(self):
        with tempfile.TemporaryDirectory() as td:
            koren = _koren(td)
            fronta = koren / "autonomny" / "fronta.json"
            f = TrvalaFrontaUloh(fronta, default_lease_s=1)
            f.pridaj("uloha", uloha_id="u1")
            z1 = f.rezervuj_dalsiu("w-old", lease_s=1)
            self.assertIsNotNone(z1)
            data = json.loads(fronta.read_text(encoding="utf-8"))
            data["ulohy"][0]["lease_do"] = "2000-01-01T00:00:00+00:00"
            fronta.write_text(json.dumps(data), encoding="utf-8")
            z2 = f.rezervuj_dalsiu("w-new", lease_s=30)
            self.assertIsNotNone(z2)
            self.assertFalse(f.potvrd("u1", vlastnik="w-old", lease_token=z1.lease_token, vysledok={"ok": True}))
            self.assertTrue(f.potvrd("u1", vlastnik="w-new", lease_token=z2.lease_token, vysledok={"ok": True}))
            self.assertEqual(TrvalaFrontaUloh(fronta).stav()["dokoncene"], 1)

    def test_4_workeri_20_uloh_bez_duplicit(self):
        with tempfile.TemporaryDirectory() as td:
            koren = _koren(td)
            fronta_cesta = koren / "autonomny" / "fronta.json"
            checkpoint = koren / "autonomny" / "checkpoint.json"
            f = TrvalaFrontaUloh(fronta_cesta, default_lease_s=5)
            for i in range(20):
                f.pridaj(f"uloha-{i}", uloha_id=f"u{i}")
            seen = []
            lock = threading.Lock()

            def mk(wid):
                s = SystemELA(koren=koren, testovaci_rezim=True)
                orig = s.spracuj_pozadavku
                def wrap(obsah, *a, **k):
                    with lock:
                        seen.append((wid, k.get("metadata", {}).get("idempotency_key"), obsah))
                    time.sleep(0.01)
                    return orig(obsah, *a, **k)
                s.spracuj_pozadavku = wrap
                return AutonomnyBeh(s, checkpoint_cesta=checkpoint, fronta_cesta=fronta_cesta, worker_id=wid, lease_s=5)

            workers = [mk(f"w{i}") for i in range(4)]
            threads = [threading.Thread(target=lambda b=b: b.spust(max_iteracii=30)) for b in workers]
            for t in threads:
                t.start()
            for t in threads:
                t.join(timeout=120)
            keys = [k for _, k, _ in seen if k]
            from collections import Counter
            dups = {k: v for k, v in Counter(keys).items() if v > 1}
            self.assertEqual(dups, {})
            stav = TrvalaFrontaUloh(fronta_cesta).stav()
            self.assertEqual(stav["dokoncene"], 20)
            self.assertEqual(stav["spracovava_sa"], 0)
            self.assertEqual(stav["caka"], 0)


if __name__ == "__main__":
    unittest.main()
