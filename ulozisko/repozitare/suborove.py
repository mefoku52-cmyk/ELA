from __future__ import annotations

import fcntl
import json
import os
import shutil
import tempfile
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable, Iterator

from jadro.spolocne.kontrakty import novy_id, teraz_iso
from pamat.rozhranie.modely import TypPamate, VysledokVyhladavania, ZaznamPamate


class ChybaUloziskaPamate(Exception):
    """Chyba pri práci s perzistentným úložiskom pamäte."""


class _ReentrantFileLock:
    """Procesne-reentrantný lock: RLock v procese + flock medzi procesmi."""

    def __init__(self, lock_cesta: Path) -> None:
        self.lock_cesta = Path(lock_cesta)
        self._rlock = threading.RLock()
        self._fd: int | None = None
        self._count = 0

    @contextmanager
    def uzamknute(self) -> Iterator[None]:
        self.lock_cesta.parent.mkdir(parents=True, exist_ok=True)
        with self._rlock:
            if self._count == 0:
                fd = os.open(str(self.lock_cesta), os.O_CREAT | os.O_RDWR)
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX)
                except Exception:
                    os.close(fd)
                    raise
                self._fd = fd
            self._count += 1
            try:
                yield
            finally:
                self._count -= 1
                if self._count == 0 and self._fd is not None:
                    try:
                        fcntl.flock(self._fd, fcntl.LOCK_UN)
                    finally:
                        os.close(self._fd)
                        self._fd = None

    def acquire(self, *args, **kwargs):
        self.lock_cesta.parent.mkdir(parents=True, exist_ok=True)
        self._rlock.acquire()
        try:
            if self._count == 0:
                fd = os.open(str(self.lock_cesta), os.O_CREAT | os.O_RDWR)
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX)
                except Exception:
                    os.close(fd)
                    self._rlock.release()
                    raise
                self._fd = fd
            self._count += 1
            return True
        except Exception:
            return False

    def release(self):
        try:
            self._count -= 1
            if self._count <= 0:
                self._count = 0
                if self._fd is not None:
                    try:
                        fcntl.flock(self._fd, fcntl.LOCK_UN)
                    finally:
                        os.close(self._fd)
                        self._fd = None
        finally:
            self._rlock.release()

    def __enter__(self):
        self.acquire()
        return self

    def __exit__(self, exc_type, exc, tb):
        self.release()
        return False


_LOCKY: dict[str, _ReentrantFileLock] = {}
_LOCKY_GUARD = threading.Lock()


def _lock_pre_cestu(lock_cesta: Path) -> _ReentrantFileLock:
    k = str(lock_cesta.resolve())
    with _LOCKY_GUARD:
        lock = _LOCKY.get(k)
        if lock is None:
            lock = _ReentrantFileLock(lock_cesta)
            _LOCKY[k] = lock
        return lock


class SuboroveUlozisko:
    """Bezpečné súborové úložisko s atomickým zápisom a lockom."""

    def __init__(self, cesta: str | Path) -> None:
        self.cesta = Path(cesta)
        self.cesta.parent.mkdir(parents=True, exist_ok=True)
        self.lock_cesta = self.cesta.with_suffix(self.cesta.suffix + ".lock")
        self._lock = _lock_pre_cestu(self.lock_cesta)
        self._data: dict[str, Any] = {"zaznamy": {}}
        self.nacitaj_zo_suboru()

    @contextmanager
    def uzamknute(self) -> Iterator[None]:
        with self._lock.uzamknute():
            yield

    @property
    def zamok(self):
        return self._lock

    def _zapis_atomicky(self, data: dict[str, Any]) -> None:
        self.cesta.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(
            prefix=self.cesta.name + ".",
            suffix=".tmp",
            dir=str(self.cesta.parent),
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp_name, self.cesta)
            self._fsync_dir(self.cesta.parent)
        except Exception:
            try:
                os.close(fd)
            except Exception:
                pass
            try:
                if os.path.exists(tmp_name):
                    os.unlink(tmp_name)
            except Exception:
                pass
            raise
        bak = self.cesta.with_suffix(self.cesta.suffix + ".bak")
        try:
            self._kopiruj_atomicky(self.cesta, bak)
        except Exception:
            # záloha je best-effort, hlavné dáta sú už zapísané
            pass

    def _kopiruj_atomicky(self, src: Path, dst: Path) -> None:
        fd, tmp_name = tempfile.mkstemp(prefix=dst.name + ".", suffix=".tmp", dir=str(dst.parent))
        try:
            with os.fdopen(fd, "wb") as f:
                with src.open("rb") as sf:
                    shutil.copyfileobj(sf, f)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp_name, dst)
            self._fsync_dir(dst.parent)
        except Exception:
            try:
                os.close(fd)
            except Exception:
                pass
            try:
                if os.path.exists(tmp_name):
                    os.unlink(tmp_name)
            except Exception:
                pass
            raise

    def _fsync_dir(self, path: Path) -> None:
        try:
            dfd = os.open(str(path), os.O_DIRECTORY)
            try:
                os.fsync(dfd)
            finally:
                os.close(dfd)
        except Exception:
            pass

    def _nacitaj_json(self, cesta: Path) -> dict[str, Any]:
        with cesta.open("r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict) and "zaznamy" in data and isinstance(data["zaznamy"], dict):
            return data
        if isinstance(data, dict):
            looks_like_records = bool(data) and all(isinstance(v, dict) for v in data.values())
            if looks_like_records and "zaznamy" not in data:
                return {"zaznamy": data}
            if "zaznamy" not in data:
                return {"zaznamy": {}}
        raise ChybaUloziskaPamate(f"Neplatný formát úložiska: {cesta}")

    def _nacitaj_zo_suboru_bez_locku(self) -> dict[str, Any]:
        if not self.cesta.exists():
            self._data = {"zaznamy": {}}
            return self._data
        bak = self.cesta.with_suffix(self.cesta.suffix + ".bak")
        try:
            self._data = self._nacitaj_json(self.cesta)
            return self._data
        except Exception as e:
            if bak.exists():
                try:
                    data = self._nacitaj_json(bak)
                    self._zapis_atomicky(data)
                    self._data = data
                    return self._data
                except Exception:
                    pass
            raise ChybaUloziskaPamate(f"Poškodené úložisko pamäte: {e}") from e

    def nacitaj_zo_suboru(self) -> dict[str, Any]:
        with self.uzamknute():
            return self._nacitaj_zo_suboru_bez_locku()

    def uloz_do_suboru(self, data: dict[str, Any] | None = None) -> None:
        with self.uzamknute():
            if data is not None:
                self._data = data
            payload = self._data if isinstance(self._data, dict) else {"zaznamy": {}}
            if "zaznamy" not in payload or not isinstance(payload["zaznamy"], dict):
                payload = {"zaznamy": {}}
            self._zapis_atomicky(payload)
            self._data = payload

    def nacitaj(self) -> dict[str, Any]:
        with self.uzamknute():
            data = self._nacitaj_zo_suboru_bez_locku()
            return json.loads(json.dumps(data, ensure_ascii=False))

    def uloz(self, zaznam: ZaznamPamate) -> None:
        """Kompatibilný záznamový zápis cez atomické úložisko."""
        raw = zaznam.ako_slovnik()
        ident = str(raw.get("identifikator") or "")
        if not ident:
            raise ValueError("identifikator_zaznamu_chyba")
        with self.uzamknute():
            data = self._nacitaj_zo_suboru_bez_locku()
            data.setdefault("zaznamy", {})[ident] = raw
            self._zapis_atomicky(data)
            self._data = data

    def uprav_atomicky(self, mutacia: Callable[[dict[str, Any]], Any]) -> Any:
        with self.uzamknute():
            data = self._nacitaj_zo_suboru_bez_locku()
            if "zaznamy" not in data or not isinstance(data["zaznamy"], dict):
                data = {"zaznamy": {}}
            vysledok = mutacia(data)
            json.dumps(data, ensure_ascii=False)
            self._zapis_atomicky(data)
            self._data = data
            return vysledok

    def upgrad_atomicky(self, funkcia: Callable[[dict[str, Any]], Any]) -> Any:
        return self.uprav_atomicky(funkcia)

    @property
    def data(self) -> dict[str, Any]:
        return self.nacitaj()


class DlhodobaPamatRepo:
    """Repozitár dlhodobej pamäte s bezpečnou perzistenciou."""

    def __init__(self, cesta: str | Path) -> None:
        self.cesta = Path(cesta)
        self._ulozisko = SuboroveUlozisko(self.cesta)

    def _ako_zaznam(self, data: dict[str, Any]) -> ZaznamPamate:
        if not isinstance(data, dict):
            raise ChybaUloziskaPamate("Neplatný záznam pamäte")
        return ZaznamPamate(
            identifikator=str(data.get("identifikator") or novy_id("lm")),
            typ=str(data.get("typ") or TypPamate.SEMANTICKA.value),
            obsah=str(data.get("obsah") or ""),
            metadata=dict(data.get("metadata") or {}),
            povod=str(data.get("povod") or "neznamy"),
            doveryhodnost=float(data.get("doveryhodnost", 0.5)),
            cas_vytvorenia=str(data.get("cas_vytvorenia") or teraz_iso()),
            cas_aktualizacie=str(data.get("cas_aktualizacie") or teraz_iso()),
            korelacny_identifikator=data.get("korelacny_identifikator"),
            aktivny=bool(data.get("aktivny", True)),
        )

    def _najdi_duplikat(self, zaznamy: dict[str, Any], z: ZaznamPamate) -> str | None:
        for ident, raw in zaznamy.items():
            if not isinstance(raw, dict):
                continue
            if not bool(raw.get("aktivny", True)):
                continue
            if str(raw.get("typ", "")) == z.typ and str(raw.get("obsah", "")) == z.obsah:
                return str(ident)
        return None

    def uloz(self, zaznam: ZaznamPamate) -> ZaznamPamate:
        def mut(data: dict[str, Any]) -> ZaznamPamate:
            zaznamy = data.setdefault("zaznamy", {})
            exist_id = self._najdi_duplikat(zaznamy, zaznam)
            if exist_id and exist_id in zaznamy:
                raw = dict(zaznamy[exist_id])
                raw["doveryhodnost"] = max(float(raw.get("doveryhodnost", 0.5)), float(zaznam.doveryhodnost))
                meta = dict(raw.get("metadata") or {})
                for k, v in dict(zaznam.metadata or {}).items():
                    meta.setdefault(k, v)
                raw["metadata"] = meta
                raw["povod"] = raw.get("povod") or zaznam.povod
                raw["cas_aktualizacie"] = teraz_iso()
                if zaznam.korelacny_identifikator:
                    raw["korelacny_identifikator"] = zaznam.korelacny_identifikator
                zaznamy[exist_id] = raw
                return self._ako_zaznam(raw)

            ident = zaznam.identifikator or novy_id("lm")
            raw = zaznam.ako_slovnik()
            raw["identifikator"] = ident
            raw.setdefault("cas_vytvorenia", teraz_iso())
            raw["cas_aktualizacie"] = teraz_iso()
            raw.setdefault("aktivny", True)
            zaznamy[ident] = raw
            return self._ako_zaznam(raw)

        return self._ulozisko.uprav_atomicky(mut)

    def vyhladaj_idempotentny_vysledok(self, idempotency_key: str) -> ZaznamPamate | None:
        """Presne vyhľadá starý idempotency záznam bez textového limitu."""
        with self._ulozisko.uzamknute():
            data = self._ulozisko._nacitaj_zo_suboru_bez_locku()
            for raw in data.get("zaznamy", {}).values():
                if not isinstance(raw, dict) or not bool(raw.get("aktivny", True)):
                    continue
                metadata = raw.get("metadata") or {}
                if (
                    isinstance(metadata, dict)
                    and metadata.get("typ_zaznamu") == "idempotentny_vysledok"
                    and str(metadata.get("idempotency_key")) == str(idempotency_key)
                ):
                    return self._ako_zaznam(raw)
        return None

    def nacitaj(self, identifikator: str) -> ZaznamPamate | None:
        with self._ulozisko.uzamknute():
            data = self._ulozisko._nacitaj_zo_suboru_bez_locku()
            raw = data.get("zaznamy", {}).get(identifikator)
            if not isinstance(raw, dict):
                return None
            return self._ako_zaznam(raw)

    def vyhladaj(self, dotaz: str = "", limit: int = 10, typ: str | None = None) -> VysledokVyhladavania:
        with self._ulozisko.uzamknute():
            data = self._ulozisko._nacitaj_zo_suboru_bez_locku()
            q = (dotaz or "").lower().strip()
            vysledky: list[ZaznamPamate] = []
            for raw in data.get("zaznamy", {}).values():
                if not isinstance(raw, dict):
                    continue
                z = self._ako_zaznam(raw)
                if not z.aktivny:
                    continue
                if typ and z.typ != typ:
                    continue
                if q and q not in z.obsah.lower() and q not in json.dumps(z.metadata, ensure_ascii=False).lower():
                    continue
                vysledky.append(z)
                if len(vysledky) >= max(0, int(limit)):
                    break
            return VysledokVyhladavania(zaznamy=vysledky, pocet=len(vysledky))

    def aktualizuj(self, identifikator: str, **zmeny: Any) -> ZaznamPamate | None:
        def mut(data: dict[str, Any]) -> ZaznamPamate | None:
            zaznamy = data.setdefault("zaznamy", {})
            raw = zaznamy.get(identifikator)
            if not isinstance(raw, dict):
                return None
            raw = dict(raw)
            if "metadata" in zmeny and isinstance(zmeny["metadata"], dict):
                raw["metadata"] = dict(zmeny.pop("metadata"))
            for k, v in zmeny.items():
                if k in {"obsah", "typ", "povod", "korelacny_identifikator", "aktivny"}:
                    raw[k] = v
                elif k == "doveryhodnost":
                    raw[k] = float(v)
                elif k == "metadata" and isinstance(v, dict):
                    raw["metadata"] = dict(v)
            raw["cas_aktualizacie"] = teraz_iso()
            zaznamy[identifikator] = raw
            return self._ako_zaznam(raw)

        return self._ulozisko.uprav_atomicky(mut)

    def deaktivuj(self, identifikator: str, dovod: str = "") -> bool:
        def mut(data: dict[str, Any]) -> bool:
            zaznamy = data.setdefault("zaznamy", {})
            raw = zaznamy.get(identifikator)
            if not isinstance(raw, dict):
                return False
            raw = dict(raw)
            raw["aktivny"] = False
            meta = dict(raw.get("metadata") or {})
            if dovod:
                meta["dovod_deaktivacie"] = dovod
            raw["metadata"] = meta
            raw["cas_aktualizacie"] = teraz_iso()
            zaznamy[identifikator] = raw
            return True

        return bool(self._ulozisko.uprav_atomicky(mut))

    def vymaz(self, identifikator: str) -> bool:
        def mut(data: dict[str, Any]) -> bool:
            zaznamy = data.setdefault("zaznamy", {})
            if identifikator in zaznamy:
                del zaznamy[identifikator]
                return True
            return False

        return bool(self._ulozisko.uprav_atomicky(mut))

    @property
    def _data(self) -> dict[str, Any]:
        with self._ulozisko.uzamknute():
            return self._ulozisko._nacitaj_zo_suboru_bez_locku().get("zaznamy", {})

    def vyhladaj_podle_identifikatora(self, identifikator: str):
        return self.nacitaj(identifikator)
