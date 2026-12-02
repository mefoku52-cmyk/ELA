import json
import tempfile
import threading
from pathlib import Path

from behove_prostredie.autonomny_beh import AutonomnyBeh, TrvalaFrontaUloh
from behove_prostredie.orchestrator import SystemELA














def test_fronta_lease_zabrani_duplicitnemu_spracovaniu_dvoma_workermi():
    with tempfile.TemporaryDirectory() as td:
        koren = Path(td)
        checkpoint = koren / "autonomny" / "checkpoint.json"
        fronta_cesta = koren / "autonomny" / "fronta.json"
        fronta = TrvalaFrontaUloh(fronta_cesta, default_lease_s=30)
        for i in range(4):
            fronta.pridaj(f"uloha {i}", uloha_id=f"u{i}")

        s1 = SystemELA(koren=koren, testovaci_rezim=True)
        s2 = SystemELA(koren=koren, testovaci_rezim=True)
        seen = []
        lock = threading.Lock()
        orig1 = s1.spracuj_pozadavku
        orig2 = s2.spracuj_pozadavku

        def w1(obsah, *a, **k):
            with lock:
                seen.append(obsah)
            return orig1(obsah, *a, **k)

        def w2(obsah, *a, **k):
            with lock:
                seen.append(obsah)
            return orig2(obsah, *a, **k)

        s1.spracuj_pozadavku = w1
        s2.spracuj_pozadavku = w2
        b1 = AutonomnyBeh(s1, checkpoint_cesta=checkpoint, fronta_cesta=fronta_cesta, worker_id="w1", lease_s=30)
        b2 = AutonomnyBeh(s2, checkpoint_cesta=checkpoint, fronta_cesta=fronta_cesta, worker_id="w2", lease_s=30)
        t1 = threading.Thread(target=lambda: b1.spust(max_iteracii=4))
        t2 = threading.Thread(target=lambda: b2.spust(max_iteracii=4))
        t1.start(); t2.start(); t1.join(); t2.join()

        from collections import Counter
        c = Counter(seen)
        assert all(v == 1 for v in c.values())
        stav = TrvalaFrontaUloh(fronta_cesta).stav()
        assert stav["dokoncene"] == 4
        assert stav["caka"] == 0
        assert stav["spracovava_sa"] == 0


def test_vyprsany_lease_sa_znovu_rezervuje():
    with tempfile.TemporaryDirectory() as td:
        fq = Path(td) / "f.json"
        f = TrvalaFrontaUloh(fq, default_lease_s=1)
        f.pridaj("u1", uloha_id="u1")
        z = f.rezervuj_dalsiu("w1", lease_s=1)
        assert z is not None
        data = json.loads(fq.read_text(encoding="utf-8"))
        data["ulohy"][0]["lease_do"] = "2000-01-01T00:00:00+00:00"
        fq.write_text(json.dumps(data), encoding="utf-8")
        z2 = f.rezervuj_dalsiu("w2", lease_s=30)
        assert z2 is not None
        assert z2.uloha_id == "u1"
        assert z2.vlastnik == "w2"
        assert z2.pokusov == 2


def test_stary_worker_nemoze_potvrdit_po_prebrati_lease():
    with tempfile.TemporaryDirectory() as td:
        fq = Path(td) / "f.json"
        f = TrvalaFrontaUloh(fq, default_lease_s=1)
        f.pridaj("u1", uloha_id="u1")
        z1 = f.rezervuj_dalsiu("w1", lease_s=1)
        assert z1 is not None
        data = json.loads(fq.read_text(encoding="utf-8"))
        data["ulohy"][0]["lease_do"] = "2000-01-01T00:00:00+00:00"
        fq.write_text(json.dumps(data), encoding="utf-8")
        z2 = f.rezervuj_dalsiu("w2", lease_s=30)
        assert z2 is not None
        ok_stary = f.potvrd("u1", vlastnik="w1", lease_token=z1.lease_token, vysledok={"x": 1})
        assert ok_stary is False
        ok_novy = f.potvrd("u1", vlastnik="w2", lease_token=z2.lease_token, vysledok={"x": 2})
        assert ok_novy is True
        stav = TrvalaFrontaUloh(fq).stav()
        assert stav["dokoncene"] == 1


def test_idempotency_key_zabrani_duplicitnemu_cache_efektu():
    with tempfile.TemporaryDirectory() as td:
        koren = Path(td)
        fronta_cesta = koren / "autonomny" / "fronta.json"
        checkpoint = koren / "autonomny" / "checkpoint.json"
        f = TrvalaFrontaUloh(fronta_cesta, default_lease_s=1)
        f.pridaj("u1", uloha_id="u1")

        s1 = SystemELA(koren=koren, testovaci_rezim=True)
        calls = {"n": 0}
        orig = s1.spracuj_pozadavku

        def side_effect(*a, **k):
            calls["n"] += 1
            r = orig(*a, **k)
            if calls["n"] == 1:
                raise RuntimeError("crash before ack")
            return r

        s1.spracuj_pozadavku = side_effect
        b1 = AutonomnyBeh(s1, checkpoint_cesta=checkpoint, fronta_cesta=fronta_cesta, worker_id="w1", lease_s=1)
        try:
            b1.spust(max_iteracii=1)
        except Exception:
            pass

        data = json.loads(fronta_cesta.read_text(encoding="utf-8"))
        data["ulohy"][0]["lease_do"] = "2000-01-01T00:00:00+00:00"
        data["ulohy"][0]["stav"] = "caka"
        data["ulohy"][0]["vlastnik"] = None
        data["ulohy"][0]["lease_token"] = None
        fronta_cesta.write_text(json.dumps(data), encoding="utf-8")

        s2 = SystemELA(koren=koren, testovaci_rezim=True)
        calls2 = {"n": 0}
        orig2 = s2.spracuj_pozadavku
        s2.spracuj_pozadavku = lambda *a, **k: (calls2.__setitem__("n", calls2["n"] + 1), orig2(*a, **k))[1]
        b2 = AutonomnyBeh(s2, checkpoint_cesta=checkpoint, fronta_cesta=fronta_cesta, worker_id="w2", lease_s=30)
        st = b2.spust(max_iteracii=2)
        assert calls["n"] == 1
        assert calls2["n"] == 1
        assert st.posledny_vysledok is not None
        assert st.posledny_vysledok.get("metadata", {}).get("idempotentne_z_cache") is True


def test_vysoka_zataz_viac_workerov_bez_duplicit():
    with tempfile.TemporaryDirectory() as td:
        koren = Path(td)
        checkpoint = koren / "autonomny" / "checkpoint.json"
        fronta_cesta = koren / "autonomny" / "fronta.json"
        f = TrvalaFrontaUloh(fronta_cesta, default_lease_s=5)
        for i in range(20):
            f.pridaj(f"u{i}", uloha_id=f"u{i}")
        seen = []
        lock = threading.Lock()

        def make_worker(wid):
            s = SystemELA(koren=koren, testovaci_rezim=True)
            orig = s.spracuj_pozadavku

            def wrapped(obsah, *a, **k):
                with lock:
                    seen.append(obsah)
                return orig(obsah, *a, **k)

            s.spracuj_pozadavku = wrapped
            return AutonomnyBeh(s, checkpoint_cesta=checkpoint, fronta_cesta=fronta_cesta, worker_id=wid, lease_s=5)

        workers = [make_worker(f"w{i}") for i in range(4)]
        threads = [threading.Thread(target=lambda b=b: b.spust(max_iteracii=20)) for b in workers]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        from collections import Counter
        c = Counter(seen)
        assert all(v == 1 for v in c.values())
        stav = TrvalaFrontaUloh(fronta_cesta).stav()
        assert stav["dokoncene"] == 20
        assert stav["spracovava_sa"] == 0




