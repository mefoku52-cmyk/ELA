"""Kontrolovateľný autonómny cyklus ELA.

Bezpečný by default: read-only spracovanie cez orchestrátor, stop signál,
nudzové zastavenie, limit iterácií, odolný checkpoint a trvalá fronta úloh.
"""
from __future__ import annotations

import fcntl
import hashlib
import json
import os
import threading
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from jadro.spolocne.kontrakty import novy_id, teraz_iso
from behove_prostredie.idempotency import IdempotencyCriticalError


def _fsync_dir(path: Path) -> None:
    try:
        fd = os.open(str(path), os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    except Exception:
        pass


def _atomicky_zapis_json(cesta: Path, data: dict[str, Any]) -> None:
    cesta.parent.mkdir(parents=True, exist_ok=True)
    tmp = cesta.with_suffix(cesta.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, cesta)
    _fsync_dir(cesta.parent)
    bak = cesta.with_suffix(cesta.suffix + ".bak")
    try:
        tmp_bak = bak.with_suffix(bak.suffix + ".tmp")
        with tmp_bak.open("w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_bak, bak)
        _fsync_dir(bak.parent)
    except Exception:
        pass


def _bezpecne_nacitaj_json(cesta: Path) -> tuple[dict[str, Any] | None, str | None]:
    if not cesta.exists():
        return None, None
    def _load(p: Path) -> dict[str, Any]:
        with p.open("r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            raise ValueError("checkpoint musi byt objekt")
        return data
    try:
        return _load(cesta), None
    except Exception as e:
        bak = cesta.with_suffix(cesta.suffix + ".bak")
        if bak.exists():
            try:
                data = _load(bak)
                try:
                    _atomicky_zapis_json(cesta, data)
                except Exception:
                    pass
                return data, f"obnovene_z_bak:{type(e).__name__}"
            except Exception as e2:
                return None, f"poskodeny_checkpoint:{type(e).__name__};bak:{type(e2).__name__}"
        return None, f"poskodeny_checkpoint:{type(e).__name__}"


class _SuborovyLock:
    """Procesne-reentrantný súborový lock zdieľaný v rámci procesu podľa cesty."""

    def __init__(self, cesta: Path) -> None:
        self.cesta = Path(cesta)
        self._fd: int | None = None
        self._local = threading.RLock()
        self._count = 0

    def acquire(self, blocking: bool = True) -> bool:
        self._local.acquire()
        try:
            self.cesta.parent.mkdir(parents=True, exist_ok=True)
            if self._count == 0:
                fd = os.open(str(self.cesta), os.O_CREAT | os.O_RDWR)
                flags = fcntl.LOCK_EX | (0 if blocking else fcntl.LOCK_NB)
                try:
                    fcntl.flock(fd, flags)
                except BlockingIOError:
                    os.close(fd)
                    self._local.release()
                    return False
                except Exception:
                    os.close(fd)
                    self._local.release()
                    raise
                self._fd = fd
            self._count += 1
            return True
        except Exception:
            try:
                self._local.release()
            except Exception:
                pass
            raise

    def release(self) -> None:
        try:
            self._count -= 1
            if self._count <= 0 and self._fd is not None:
                try:
                    fcntl.flock(self._fd, fcntl.LOCK_UN)
                finally:
                    os.close(self._fd)
                    self._fd = None
                self._count = 0
        finally:
            try:
                self._local.release()
            except Exception:
                pass

    def __enter__(self):
        self.acquire(True)
        return self

    def __exit__(self, exc_type, exc, tb):
        self.release()
        return False


_LOCKY: dict[str, _SuborovyLock] = {}
_LOCKY_GUARD = threading.Lock()


def _lock_pre_cestu(cesta: Path) -> _SuborovyLock:
    k = str(Path(cesta).resolve())
    with _LOCKY_GUARD:
        lock = _LOCKY.get(k)
        if lock is None:
            lock = _SuborovyLock(Path(cesta))
            _LOCKY[k] = lock
        return lock


def _iso_teraz() -> str:
    return datetime.now(timezone.utc).isoformat()


def _parse_iso(cas: str | None) -> datetime | None:
    if not cas:
        return None
    try:
        c = cas.replace("Z", "+00:00")
        dt = datetime.fromisoformat(c)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except Exception:
        return None


@dataclass
class ZaznamUlohy:
    uloha_id: str
    obsah: str
    stav: str = "caka"  # caka, spracovava_sa, dokoncena, zlyhala
    pokusov: int = 0
    max_pokusov: int = 3
    vytvorene: str = field(default_factory=teraz_iso)
    aktualizovane: str = field(default_factory=teraz_iso)
    posledna_chyba: str | None = None
    vysledok: dict[str, Any] | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    vlastnik: str | None = None
    lease_do: str | None = None
    lease_token: str | None = None

    @staticmethod
    def z_obsahu(obsah: str, uloha_id: str | None = None, metadata: dict[str, Any] | None = None, max_pokusov: int = 3) -> "ZaznamUlohy":
        uid = uloha_id or f"uloha-{hashlib.sha256(f'{obsah}|{teraz_iso()}|{novy_id('u')}'.encode('utf-8')).hexdigest()[:16]}"
        return ZaznamUlohy(uloha_id=uid, obsah=obsah, metadata=dict(metadata or {}), max_pokusov=max(1, int(max_pokusov)))


class TrvalaFrontaUloh:
    def __init__(self, cesta: str | Path, default_lease_s: float = 30.0) -> None:
        self.cesta = Path(cesta)
        self.lock_cesta = self.cesta.with_suffix(self.cesta.suffix + ".lock")
        self._lock = _lock_pre_cestu(self.lock_cesta)
        self._local = threading.RLock()
        self.default_lease_s = max(1.0, float(default_lease_s))

    def _nacitaj(self) -> dict[str, Any]:
        data, chyba = _bezpecne_nacitaj_json(self.cesta)
        if data is None:
            if chyba and "poskodeny_checkpoint" in chyba:
                raise RuntimeError(f"Fronta uloh je poskodena a neobnovitelna: {chyba}")
            data = {"schema_verzia": 2, "ulohy": [], "dokoncene_ids": []}
        data.setdefault("schema_verzia", 2)
        data.setdefault("ulohy", [])
        data.setdefault("dokoncene_ids", [])
        teraz = datetime.now(timezone.utc)
        zmenene = False
        for raw in data.get("ulohy", []):
            if not isinstance(raw, dict):
                continue
            raw.setdefault("max_pokusov", 3)
            if raw.get("stav") == "spracovava_sa":
                lease_do = _parse_iso(raw.get("lease_do"))
                if lease_do is None or lease_do <= teraz:
                    pokusov = int(raw.get("pokusov", 0))
                    max_p = max(1, int(raw.get("max_pokusov", 3)))
                    raw["aktualizovane"] = teraz_iso()
                    raw["posledna_chyba"] = raw.get("posledna_chyba") or "lease_vyprsala"
                    raw["vlastnik"] = None
                    raw["lease_token"] = None
                    raw["lease_do"] = None
                    raw["stav"] = "zlyhala" if pokusov >= max_p else "caka"
                    zmenene = True
        if chyba:
            data["posledna_chyba_obnovy"] = chyba
        if zmenene:
            try:
                self._uloz(data)
            except Exception:
                pass
        return data

    def _uloz(self, data: dict[str, Any]) -> None:
        _atomicky_zapis_json(self.cesta, data)

    def pridaj(self, obsah: str, uloha_id: str | None = None, metadata: dict[str, Any] | None = None) -> ZaznamUlohy:
        with self._local, self._lock:
            data = self._nacitaj()
            z = ZaznamUlohy.z_obsahu(obsah, uloha_id=uloha_id, metadata=metadata)
            for raw in data["ulohy"]:
                if isinstance(raw, dict) and raw.get("uloha_id") == z.uloha_id:
                    return ZaznamUlohy(**{
                        k: raw.get(k)
                        for k in ZaznamUlohy.__dataclass_fields__.keys()
                        if k in raw
                    })
            if z.uloha_id in set(data.get("dokoncene_ids") or []):
                z.stav = "dokoncena"
                return z
            data["ulohy"].append(asdict(z))
            self._uloz(data)
            return z

    def pridaj_viac(self, obsahy: list[str], prefix_id: str = "uloha") -> list[ZaznamUlohy]:
        out = []
        for i, obsah in enumerate(obsahy, start=1):
            uid = f"{prefix_id}-{i:04d}-{hashlib.sha256(obsah.encode('utf-8')).hexdigest()[:10]}"
            out.append(self.pridaj(obsah, uloha_id=uid))
        return out

    def rezervuj_dalsiu(self, vlastnik: str, lease_s: float | None = None) -> ZaznamUlohy | None:
        with self._local, self._lock:
            data = self._nacitaj()
            dokoncene = set(data.get("dokoncene_ids") or [])
            zmenene = False
            teraz = datetime.now(timezone.utc)
            lease_s = self.default_lease_s if lease_s is None else max(1.0, float(lease_s))
            for raw in data.get("ulohy", []):
                if not isinstance(raw, dict):
                    continue
                uid = raw.get("uloha_id")
                if uid in dokoncene or raw.get("stav") == "dokoncena":
                    continue
                if raw.get("stav") == "spracovava_sa":
                    lease_do = _parse_iso(raw.get("lease_do"))
                    if lease_do is not None and lease_do > teraz:
                        continue
                    # expirovaný lease -> uvoľniť
                    pokusov = int(raw.get("pokusov", 0))
                    max_p = max(1, int(raw.get("max_pokusov", 3)))
                    raw["aktualizovane"] = teraz_iso()
                    raw["posledna_chyba"] = raw.get("posledna_chyba") or "lease_vyprsala"
                    raw["vlastnik"] = None
                    raw["lease_token"] = None
                    raw["lease_do"] = None
                    raw["stav"] = "zlyhala" if pokusov >= max_p else "caka"
                    zmenene = True
                if raw.get("stav") == "caka":
                    pokusov = int(raw.get("pokusov", 0))
                    max_p = max(1, int(raw.get("max_pokusov", 3)))
                    if pokusov >= max_p:
                        raw["stav"] = "zlyhala"
                        raw["aktualizovane"] = teraz_iso()
                        raw["posledna_chyba"] = raw.get("posledna_chyba") or "prekroceny_limit_pokusov"
                        zmenene = True
                        continue
                    token = novy_id("lease")
                    raw["stav"] = "spracovava_sa"
                    raw["pokusov"] = pokusov + 1
                    raw["aktualizovane"] = teraz_iso()
                    raw["vlastnik"] = vlastnik
                    raw["lease_token"] = token
                    raw["lease_do"] = datetime.fromtimestamp(teraz.timestamp() + lease_s, tz=timezone.utc).isoformat()
                    self._uloz(data)
                    return ZaznamUlohy(**{k: raw.get(k) for k in ZaznamUlohy.__dataclass_fields__.keys() if k in raw})
            if zmenene:
                self._uloz(data)
            return None

    def potvrd(self, uloha_id: str, vlastnik: str | None = None, lease_token: str | None = None, vysledok: dict[str, Any] | None = None) -> bool:
        with self._local, self._lock:
            data = self._nacitaj()
            dokoncene = set(data.get("dokoncene_ids") or [])
            nove = []
            potvrdene = False
            for raw in data.get("ulohy", []):
                if not isinstance(raw, dict):
                    continue
                if raw.get("uloha_id") == uloha_id:
                    if raw.get("stav") == "dokoncena" or uloha_id in dokoncene:
                        potvrdene = True
                    elif raw.get("stav") == "spracovava_sa":
                        if vlastnik is not None and raw.get("vlastnik") != vlastnik:
                            pass
                        elif lease_token is not None and raw.get("lease_token") != lease_token:
                            pass
                        elif (vlastnik is not None or lease_token is not None) and (
                            _parse_iso(raw.get("lease_do")) is None
                            or _parse_iso(raw.get("lease_do")) <= datetime.now(timezone.utc)
                        ):
                            # A worker whose lease has expired cannot acknowledge, even
                            # if nobody has reclaimed the task yet.
                            pass
                        else:
                            raw["stav"] = "dokoncena"
                            raw["aktualizovane"] = teraz_iso()
                            raw["vysledok"] = vysledok
                            raw["vlastnik"] = None
                            raw["lease_token"] = None
                            raw["lease_do"] = None
                            dokoncene.add(uloha_id)
                            potvrdene = True
                nove.append(raw)
            data["ulohy"] = nove
            data["dokoncene_ids"] = sorted(dokoncene)
            self._uloz(data)
            return potvrdene

    def zlyhala(self, uloha_id: str, chyba: str = "", vlastnik: str | None = None, lease_token: str | None = None) -> bool:
        with self._local, self._lock:
            data = self._nacitaj()
            ok = False
            for raw in data.get("ulohy", []):
                if isinstance(raw, dict) and raw.get("uloha_id") == uloha_id:
                    if raw.get("stav") != "spracovava_sa":
                        continue
                    if vlastnik is not None and raw.get("vlastnik") != vlastnik:
                        continue
                    if lease_token is not None and raw.get("lease_token") != lease_token:
                        continue
                    raw["stav"] = "zlyhala"
                    raw["aktualizovane"] = teraz_iso()
                    raw["posledna_chyba"] = chyba
                    raw["vlastnik"] = None
                    raw["lease_token"] = None
                    raw["lease_do"] = None
                    ok = True
            self._uloz(data)
            return ok

    def vrat_do_fronty(self, uloha_id: str, chyba: str = "", vlastnik: str | None = None, lease_token: str | None = None) -> bool:
        with self._local, self._lock:
            data = self._nacitaj()
            ok = False
            for raw in data.get("ulohy", []):
                if isinstance(raw, dict) and raw.get("uloha_id") == uloha_id:
                    if raw.get("stav") != "spracovava_sa":
                        continue
                    if vlastnik is not None and raw.get("vlastnik") != vlastnik:
                        continue
                    if lease_token is not None and raw.get("lease_token") != lease_token:
                        continue
                    pokusov = int(raw.get("pokusov", 0))
                    max_p = max(1, int(raw.get("max_pokusov", 3)))
                    raw["aktualizovane"] = teraz_iso()
                    raw["posledna_chyba"] = chyba
                    raw["vlastnik"] = None
                    raw["lease_token"] = None
                    raw["lease_do"] = None
                    raw["stav"] = "zlyhala" if pokusov >= max_p else "caka"
                    ok = True
            self._uloz(data)
            return ok

    def obnov_lease(self, uloha_id: str, vlastnik: str, lease_token: str, lease_s: float | None = None) -> bool:
        with self._local, self._lock:
            data = self._nacitaj()
            lease_s = self.default_lease_s if lease_s is None else max(1.0, float(lease_s))
            ok = False
            teraz = datetime.now(timezone.utc)
            for raw in data.get("ulohy", []):
                if isinstance(raw, dict) and raw.get("uloha_id") == uloha_id and raw.get("stav") == "spracovava_sa":
                    if raw.get("vlastnik") == vlastnik and raw.get("lease_token") == lease_token:
                        raw["lease_do"] = datetime.fromtimestamp(teraz.timestamp() + lease_s, tz=timezone.utc).isoformat()
                        raw["aktualizovane"] = teraz_iso()
                        ok = True
            if ok:
                self._uloz(data)
            return ok

    def stav(self) -> dict[str, Any]:
        with self._local, self._lock:
            data = self._nacitaj()
            ulohy = [u for u in data.get("ulohy", []) if isinstance(u, dict)]
            return {
                "celkom": len(ulohy),
                "caka": sum(1 for u in ulohy if u.get("stav") == "caka"),
                "spracovava_sa": sum(1 for u in ulohy if u.get("stav") == "spracovava_sa"),
                "dokoncene": sum(1 for u in ulohy if u.get("stav") == "dokoncena"),
                "zlyhala": sum(1 for u in ulohy if u.get("stav") == "zlyhala"),
                "dokoncene_ids": len(data.get("dokoncene_ids") or []),
                "posledna_chyba_obnovy": data.get("posledna_chyba_obnovy"),
            }


@dataclass
class StavAutonomnehoBehu:
    beh_id: str
    bezi: bool = False
    iteracia: int = 0
    posledny_vysledok: dict[str, Any] | None = None
    chyba: str | None = None
    zaciatok: str = field(default_factory=teraz_iso)
    koniec: str | None = None
    identifikator_relacie: str = "autonomna-relacia"
    checkpoint_cesta: str | None = None
    obnovene_z_checkpointu: bool = False
    posledny_checkpoint: str | None = None
    posledna_uloha_id: str | None = None
    dokoncene_ulohy_ids: list[str] = field(default_factory=list)
    checkpoint_chyba: str | None = None

    def ako_slovnik(self) -> dict[str, Any]:
        return asdict(self)


class AutonomnyBeh:
    def __init__(self, system: Any, stop_event: threading.Event | None = None, checkpoint_cesta: str | Path | None = None, fronta_cesta: str | Path | None = None, worker_id: str | None = None, lease_s: float = 30.0) -> None:
        self.system = system
        self.stop_event = stop_event or threading.Event()
        self._lock = threading.RLock()
        self.checkpoint_cesta = Path(checkpoint_cesta) if checkpoint_cesta is not None else None
        self._checkpoint_lock = _lock_pre_cestu(self.checkpoint_cesta.with_suffix(self.checkpoint_cesta.suffix + ".lock")) if self.checkpoint_cesta else None
        self.fronta = TrvalaFrontaUloh(Path(fronta_cesta), default_lease_s=lease_s) if fronta_cesta is not None else None
        self.worker_id = worker_id or novy_id("worker")
        self.lease_s = max(1.0, float(lease_s))
        self.stav = StavAutonomnehoBehu(beh_id=novy_id("auto"), checkpoint_cesta=str(self.checkpoint_cesta) if self.checkpoint_cesta else None)

    def _je_nudzove(self) -> bool:
        try:
            bezp = getattr(self.system, "bezpecnost", None)
            nudz = getattr(bezp, "nudzove", None)
            return bool(getattr(nudz, "je_aktivne", False))
        except Exception:
            return False

    def _uloz_checkpoint(self) -> None:
        if self.checkpoint_cesta is None:
            return
        with self._lock:
            local = self.stav.ako_slovnik()
            local["posledny_checkpoint"] = teraz_iso()
            local["dokoncene_ulohy_ids"] = sorted(set(local.get("dokoncene_ulohy_ids") or []))
            self.stav.dokoncene_ulohy_ids = list(local["dokoncene_ulohy_ids"])
        lock = self._checkpoint_lock

        def _merge_and_write() -> dict[str, Any]:
            existujuci, _ = _bezpecne_nacitaj_json(self.checkpoint_cesta)
            data = dict(local)
            if isinstance(existujuci, dict):
                exist_ids = set(existujuci.get("dokoncene_ulohy_ids") or [])
                local_ids = set(local.get("dokoncene_ulohy_ids") or [])
                data["dokoncene_ulohy_ids"] = sorted(exist_ids | local_ids)
                try:
                    data["iteracia"] = max(int(existujuci.get("iteracia") or 0), int(local.get("iteracia") or 0))
                except Exception:
                    data["iteracia"] = int(local.get("iteracia") or 0)
                # posledny_vysledok/posledna_uloha_id: preferuj novší lokálny stav tejto inštancie
                if not data.get("posledna_uloha_id") and existujuci.get("posledna_uloha_id"):
                    data["posledna_uloha_id"] = existujuci.get("posledna_uloha_id")
                if data.get("posledny_vysledok") is None and existujuci.get("posledny_vysledok") is not None:
                    data["posledny_vysledok"] = existujuci.get("posledny_vysledok")
            _atomicky_zapis_json(self.checkpoint_cesta, data)
            return data

        if lock is not None:
            with lock:
                data = _merge_and_write()
        else:
            data = _merge_and_write()
        with self._lock:
            self.stav.posledny_checkpoint = data["posledny_checkpoint"]
            self.stav.checkpoint_chyba = None
            self.stav.dokoncene_ulohy_ids = list(data.get("dokoncene_ulohy_ids") or self.stav.dokoncene_ulohy_ids)
            self.stav.iteracia = int(data.get("iteracia") or self.stav.iteracia)

    def nacitaj_checkpoint(self) -> StavAutonomnehoBehu | None:
        if self.checkpoint_cesta is None:
            return None
        lock = self._checkpoint_lock
        if lock is not None:
            with lock:
                data, chyba = _bezpecne_nacitaj_json(self.checkpoint_cesta)
        else:
            data, chyba = _bezpecne_nacitaj_json(self.checkpoint_cesta)
        if data is None:
            with self._lock:
                self.stav.checkpoint_chyba = chyba
            return None
        # Minimálna validácia schémy - poškodený/nekompletný checkpoint nesmie prepisovať stav nekontrolovane.
        if not isinstance(data.get("beh_id", "auto"), str):
            with self._lock:
                self.stav.checkpoint_chyba = "neplatna_schema_checkpointu"
            return None
        with self._lock:
            povolene = {
                "beh_id", "bezi", "iteracia", "posledny_vysledok", "chyba", "zaciatok", "koniec",
                "identifikator_relacie", "checkpoint_cesta", "obnovene_z_checkpointu", "posledny_checkpoint",
                "posledna_uloha_id", "dokoncene_ulohy_ids", "checkpoint_chyba",
            }
            for k, v in data.items():
                if k in povolene and hasattr(self.stav, k):
                    setattr(self.stav, k, v)
            self.stav.obnovene_z_checkpointu = True
            self.stav.bezi = False
            self.stav.checkpoint_cesta = str(self.checkpoint_cesta)
            self.stav.checkpoint_chyba = chyba
            self.stav.dokoncene_ulohy_ids = sorted(set(self.stav.dokoncene_ulohy_ids or []))
            try:
                self.stav.iteracia = int(self.stav.iteracia or 0)
            except Exception:
                self.stav.iteracia = 0
        return self.stav

    def zastav(self) -> None:
        self.stop_event.set()
        with self._lock:
            self.stav.bezi = False
            self.stav.koniec = teraz_iso()
        try:
            self._uloz_checkpoint()
        except Exception:
            pass

    def spust(
        self,
        vstupy: list[str] | None = None,
        generator_vstupu: Callable[[int, dict[str, Any] | None], str | None] | None = None,
        identifikator_relacie: str = "autonomna-relacia",
        max_iteracii: int = 10,
        interval_s: float = 0.0,
        schvalene: bool = False,
        reset_stop_event: bool = False,
        obnov_z_checkpointu: bool = False,
        fronta: TrvalaFrontaUloh | None = None,
    ) -> StavAutonomnehoBehu:
        if max_iteracii < 1:
            raise ValueError("max_iteracii musi byt aspon 1")
        fronta = fronta or self.fronta
        if obnov_z_checkpointu:
            self.nacitaj_checkpoint()
        if reset_stop_event:
            self.stop_event.clear()
        with self._lock:
            if self.stav.bezi:
                # ochrana pred paralelným spustením na rovnakej inštancii
                return self.stav
            self.stav.bezi = True
            self.stav.chyba = None
            self.stav.koniec = None
            self.stav.identifikator_relacie = identifikator_relacie
            self.stav.checkpoint_cesta = str(self.checkpoint_cesta) if self.checkpoint_cesta else None
            self.stav.dokoncene_ulohy_ids = sorted(set(self.stav.dokoncene_ulohy_ids or []))
        posledny: dict[str, Any] | None = self.stav.posledny_vysledok
        start_iteracia = self.stav.iteracia + 1 if obnov_z_checkpointu and self.stav.iteracia > 0 else 1
        if vstupy and fronta is not None:
            fronta.pridaj_viac(list(vstupy))
            vstupy = None
        try:
            for i in range(start_iteracia, max_iteracii + 1):
                if self.stop_event.is_set() or self._je_nudzove():
                    if self._je_nudzove():
                        self.stop_event.set()
                    break
                uloha_id = None
                obsah: str | None = None
                if fronta is not None and generator_vstupu is None and vstupy is None:
                    zaznam = fronta.rezervuj_dalsiu(vlastnik=self.worker_id, lease_s=self.lease_s)
                    if zaznam is None:
                        break
                    uloha_id = zaznam.uloha_id
                    if uloha_id in set(self.stav.dokoncene_ulohy_ids or []):
                        fronta.potvrd(uloha_id, vlastnik=self.worker_id, lease_token=zaznam.lease_token, vysledok={"preskocene": "duplicitne"})
                        continue
                    obsah = zaznam.obsah
                elif generator_vstupu is not None:
                    obsah = generator_vstupu(i, posledny)
                    uloha_id = f"gen-{i}-{hashlib.sha256(str(obsah).encode('utf-8', 'ignore')).hexdigest()[:12]}"
                elif vstupy:
                    obsah = vstupy[(i - 1) % len(vstupy)]
                    uloha_id = f"mem-{i}-{hashlib.sha256(str(obsah).encode('utf-8', 'ignore')).hexdigest()[:12]}"
                else:
                    break
                if obsah is None:
                    break
                if uloha_id and uloha_id in set(self.stav.dokoncene_ulohy_ids or []):
                    continue
                if self.stop_event.is_set() or self._je_nudzove():
                    if self._je_nudzove():
                        self.stop_event.set()
                    if fronta is not None and uloha_id and 'zaznam' in locals() and zaznam is not None:
                        fronta.vrat_do_fronty(uloha_id, chyba="zastavene_pred_spracovanim", vlastnik=self.worker_id, lease_token=zaznam.lease_token)
                    break
                try:
                    ack_attempted = False
                    request_metadata = {
                        "uloha_id": uloha_id,
                        "autonomny_beh_id": self.stav.beh_id,
                        "idempotency_key": uloha_id,
                    }
                    if (
                        fronta is not None
                        and generator_vstupu is None
                        and "zaznam" in locals()
                        and zaznam is not None
                        and zaznam.uloha_id == uloha_id
                        and isinstance(zaznam.metadata, dict)
                    ):
                        request_metadata["autonomna_uloha_metadata"] = dict(zaznam.metadata)
                    vys = self.system.spracuj_pozadavku(
                        obsah,
                        identifikator_relacie=identifikator_relacie,
                        typ_vstupu="text",
                        schvalene=schvalene,
                        metadata=request_metadata,
                    )
                    posledny = vys.ako_slovnik() if hasattr(vys, "ako_slovnik") else dict(vys)
                    with self._lock:
                        self.stav.iteracia = i
                        self.stav.posledny_vysledok = posledny
                        self.stav.posledna_uloha_id = uloha_id
                    if fronta is not None and uloha_id and 'zaznam' in locals() and zaznam is not None:
                        ack_attempted = True
                        ack_ok = fronta.potvrd(uloha_id, vlastnik=self.worker_id, lease_token=zaznam.lease_token, vysledok=posledny)
                        if not ack_ok:
                            raise RuntimeError("ACK odmietnutý: úloha už nepatrí tomuto workeru alebo lease vypršal.")
                    # Queue ACK is the durable source of truth. Persist completion in
                    # the worker checkpoint only after it succeeds; a crash between
                    # ACK and checkpoint is recovered from the queue's completed IDs.
                    if uloha_id:
                        with self._lock:
                            ids = set(self.stav.dokoncene_ulohy_ids or [])
                            ids.add(uloha_id)
                            self.stav.dokoncene_ulohy_ids = sorted(ids)
                    self._uloz_checkpoint()
                    vysledok_metadata = posledny.get("metadata") or {}
                    stav_ciela = vysledok_metadata.get("stav_ciela")
                    zdroj_overenia = vysledok_metadata.get("zdroj_overenia_ciela")
                    if (
                        hasattr(self.system, "pridaj_spatnu_vazbu")
                        and stav_ciela in {"splnene", "nesplnene"}
                        and isinstance(zdroj_overenia, str)
                        and zdroj_overenia.strip()
                    ):
                        hodnotenie = "pozitivne" if stav_ciela == "splnene" else "negativne"
                        ciel_id = vysledok_metadata.get("poznatok_id")
                        self.system.pridaj_spatnu_vazbu(
                            hodnotenie=hodnotenie,
                            komentar="autonomne_overene_vyhodnotenie",
                            ciel_id=ciel_id,
                            kontext=obsah,
                            dovod="autonomny_cyklus_overeny_ciel",
                            metadata={
                                "beh_id": self.stav.beh_id,
                                "iteracia": i,
                                "uloha_id": uloha_id,
                                "stav_ciela": stav_ciela,
                                "zdroj_overenia_ciela": zdroj_overenia.strip(),
                            },
                        )
                except IdempotencyCriticalError as e:
                    # Do not acknowledge or automatically retry an operation whose
                    # side-effect outcome cannot be proven safe. Mark terminal failure
                    # only while this worker still owns the lease.
                    if fronta is not None and uloha_id and 'zaznam' in locals() and zaznam is not None:
                        fronta.zlyhala(
                            uloha_id,
                            chyba=f"kriticka_idempotencia: {e}",
                            vlastnik=self.worker_id,
                            lease_token=zaznam.lease_token,
                        )
                    raise
                except Exception as e:
                    if not locals().get("ack_attempted", False) and fronta is not None and uloha_id and 'zaznam' in locals() and zaznam is not None:
                        fronta.vrat_do_fronty(uloha_id, chyba=str(e), vlastnik=self.worker_id, lease_token=zaznam.lease_token)
                    raise
                if fronta is not None and 'zaznam' in locals() and zaznam is not None and uloha_id:
                    try:
                        fronta.obnov_lease(uloha_id, self.worker_id, zaznam.lease_token, self.lease_s)
                    except Exception:
                        pass
                if interval_s > 0:
                    koniec = time.monotonic() + interval_s
                    while time.monotonic() < koniec:
                        if self.stop_event.is_set() or self._je_nudzove():
                            if self._je_nudzove():
                                self.stop_event.set()
                            break
                        if fronta is not None and 'zaznam' in locals() and zaznam is not None and uloha_id:
                            try:
                                fronta.obnov_lease(uloha_id, self.worker_id, zaznam.lease_token, self.lease_s)
                            except Exception:
                                pass
                        time.sleep(min(0.05, interval_s))
            with self._lock:
                self.stav.bezi = False
                self.stav.koniec = teraz_iso()
            self._uloz_checkpoint()
            return self.stav
        except Exception as e:
            with self._lock:
                self.stav.bezi = False
                self.stav.chyba = str(e)
                self.stav.koniec = teraz_iso()
            try:
                self._uloz_checkpoint()
            except Exception:
                pass
            return self.stav
