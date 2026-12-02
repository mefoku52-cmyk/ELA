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

_REPO = Path(__file__).resolve().parents[2]

from behove_prostredie.autonomny_beh import AutonomnyBeh, TrvalaFrontaUloh
from behove_prostredie.orchestrator import SystemELA


def _koren(td: str) -> Path:
    koren = Path(td)
    (koren / "konfiguracia").mkdir(parents=True, exist_ok=True)
    shutil.copy(_REPO / "konfiguracia/vychodzie_hodnoty.toml", koren / "konfiguracia/vychodzie_hodnoty.toml")
    (koren / "ulozisko" / "data").mkdir(parents=True, exist_ok=True)
    return koren


WORKER_CODE = r'''
import json, os, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from behove_prostredie.autonomny_beh import AutonomnyBeh
from behove_prostredie.orchestrator import SystemELA
koren, fronta, checkpoint, marker = map(Path, sys.argv[2:6])
worker_id = sys.argv[6]
s = SystemELA(koren=koren, testovaci_rezim=True)
orig = s.spracuj_pozadavku
def wrapped(obsah, *args, **kwargs):
    result = orig(obsah, *args, **kwargs)
    key = (kwargs.get("metadata") or {}).get("idempotency_key")
    row = {"worker": worker_id, "idempotency": key,
           "idempotentne_z_cache": bool(result.metadata.get("idempotentne_z_cache")),
           "vysledok_id": result.identifikator_pozadavky}
    with marker.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row) + "\n"); f.flush(); os.fsync(f.fileno())
    if worker_id == "w-kill":
        os._exit(73)
    return result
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

            TrvalaFrontaUloh(fronta, default_lease_s=1).pridaj(
                "uloha-kill", uloha_id="u-kill"
            )

            repo = str(_REPO)

            p1 = subprocess.run(
                [
                    sys.executable, "-c", WORKER_CODE,
                    repo, str(koren), str(fronta), str(checkpoint),
                    str(marker), "w-kill",
                ],
                capture_output=True, text=True, timeout=120,
            )

            self.assertEqual(p1.returncode, 73, p1.stdout + "\\n" + p1.stderr)
            self.assertTrue(marker.exists(), "Prvý worker nevytvoril marker.")

            first_lines = [
                json.loads(line)
                for line in marker.read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
            self.assertEqual(len(first_lines), 1)
            first = first_lines[0]

            self.assertEqual(first["worker"], "w-kill")
            self.assertEqual(first["idempotency"], "u-kill")
            self.assertFalse(first["idempotentne_z_cache"])
            self.assertTrue(first["vysledok_id"])

            # Prvý proces už skončil. Počkáme na prirodzenú expiráciu lease.
            time.sleep(1.2)

            p2 = subprocess.run(
                [
                    sys.executable, "-c", WORKER_CODE,
                    repo, str(koren), str(fronta), str(checkpoint),
                    str(marker), "w-recover",
                ],
                capture_output=True, text=True, timeout=120,
            )

            self.assertEqual(p2.returncode, 0, p2.stdout + "\\n" + p2.stderr)

            lines = [
                json.loads(line)
                for line in marker.read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
            self.assertEqual(len(lines), 2)

            recovered = [x for x in lines if x["worker"] == "w-recover"]
            self.assertEqual(len(recovered), 1)
            second = recovered[0]

            self.assertEqual(second["idempotency"], "u-kill")
            self.assertTrue(second["idempotentne_z_cache"])

            stav = TrvalaFrontaUloh(fronta).stav()
            self.assertEqual(stav["dokoncene"], 1)
            self.assertEqual(stav["spracovava_sa"], 0)

            s2 = SystemELA(koren=koren, testovaci_rezim=True)
            recs = s2.pamat.dlhodoba.vyhladaj("u-kill", limit=50).zaznamy
            idem = [
                r for r in recs
                if (r.metadata or {}).get("idempotency_key") == "u-kill"
                and (r.metadata or {}).get("typ_zaznamu") == "idempotentny_vysledok"
            ]
            self.assertEqual(len(idem), 1)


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
