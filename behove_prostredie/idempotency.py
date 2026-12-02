"""Trvalý fail-closed journal pre idempotentné požiadavky.

Rezervácia sa zapíše a fsyncne pred vykonaním požiadavky. Záznam, ktorý po páde
zostane v stave ``processing``, sa nikdy automaticky neopakuje: výsledok vedľajšieho
účinku môže byť neznámy, preto je potrebné manuálne preverenie.
"""
from __future__ import annotations

import fcntl
import hashlib
import json
import os
import tempfile
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator


class IdempotencyCriticalError(RuntimeError):
    """Kritická chyba, pri ktorej sa požiadavka nesmie ACK-nuť ani zopakovať."""


_LOCKS: dict[str, threading.RLock] = {}
_LOCKS_GUARD = threading.Lock()


def _thread_lock(path: Path) -> threading.RLock:
    key = str(path.resolve())
    with _LOCKS_GUARD:
        lock = _LOCKS.get(key)
        if lock is None:
            lock = threading.RLock()
            _LOCKS[key] = lock
        return lock


class IdempotencyJournal:
    """Súborový journal, oddelený od sémantickej pamäte Ely.

    Každý kľúč má vlastný stavový súbor aj flock, takže rôzne kľúče môžu
    prebiehať súbežne a rovnaký kľúč serializujú aj samostatné procesy.
    """

    def __init__(self, koren: str | Path) -> None:
        self.koren = Path(koren)

    @staticmethod
    def _digest(key: str) -> str:
        return hashlib.sha256(key.encode("utf-8")).hexdigest()

    def _cesty(self, key: str) -> tuple[Path, Path]:
        digest = self._digest(key)
        return self.koren / f"{digest}.json", self.koren / f"{digest}.lock"

    @contextmanager
    def zamkni(self, key: str) -> Iterator[None]:
        if not isinstance(key, str) or not key.strip():
            raise IdempotencyCriticalError("Idempotency key musí byť neprázdny text.")
        _, lock_path = self._cesty(key)
        lock_path.parent.mkdir(parents=True, exist_ok=True)
        thread_lock = _thread_lock(lock_path)
        with thread_lock:
            try:
                fd = os.open(str(lock_path), os.O_CREAT | os.O_RDWR, 0o600)
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX)
                    yield
                finally:
                    try:
                        fcntl.flock(fd, fcntl.LOCK_UN)
                    finally:
                        os.close(fd)
            except IdempotencyCriticalError:
                raise
            except Exception as exc:
                raise IdempotencyCriticalError(f"Nepodarilo sa zamknúť idempotency key: {exc}") from exc

    def nacitaj(self, key: str) -> dict[str, Any] | None:
        path, _ = self._cesty(key)
        if not path.exists():
            return None
        try:
            with path.open("r", encoding="utf-8") as f:
                record = json.load(f)
            if not isinstance(record, dict) or record.get("key") != key:
                raise ValueError("neplatná schéma alebo nesúlad kľúča")
            if record.get("state") not in {"processing", "completed"}:
                raise ValueError("neznámy stav idempotency záznamu")
            return record
        except Exception as exc:
            raise IdempotencyCriticalError(f"Idempotency záznam sa nedá bezpečne načítať: {exc}") from exc

    def rezervuj(self, key: str, owner: str) -> None:
        path, _ = self._cesty(key)
        exist = self.nacitaj(key)
        if exist is not None:
            if exist.get("state") == "completed":
                raise IdempotencyCriticalError("Idempotency kľúč je už dokončený; použi uložený výsledok.")
            raise IdempotencyCriticalError(
                "Predchádzajúce spracovanie zostalo v neurčitom stave; opakovanie je zablokované kvôli ochrane pred duplicitným účinkom."
            )
        self._zapis(path, {"schema_version": 1, "key": key, "state": "processing", "owner": owner})
        ulozeny = self.nacitaj(key)
        if not ulozeny or ulozeny.get("state") != "processing" or ulozeny.get("owner") != owner:
            raise IdempotencyCriticalError("Rezerváciu idempotency key sa nepodarilo overiť po zápise.")

    def importuj_dokonceny(self, key: str, owner: str, result: dict[str, Any]) -> None:
        """Migruje overený legacy cache výsledok; volajúci musí držať key lock."""
        path, _ = self._cesty(key)
        if self.nacitaj(key) is not None:
            raise IdempotencyCriticalError("Idempotency záznam sa zmenil počas migrácie legacy výsledku.")
        completed = {
            "schema_version": 1,
            "key": key,
            "state": "completed",
            "owner": owner,
            "result": result,
            "migrated_from_legacy": True,
        }
        self._zapis(path, completed)
        verified = self.nacitaj(key)
        if not verified or verified.get("state") != "completed" or verified.get("result") != result:
            raise IdempotencyCriticalError("Legacy cache výsledok sa nepodarilo overiť po migrácii.")

    def dokonc(self, key: str, owner: str, result: dict[str, Any]) -> None:
        path, _ = self._cesty(key)
        current = self.nacitaj(key)
        if not current or current.get("state") != "processing" or current.get("owner") != owner:
            raise IdempotencyCriticalError("Idempotency rezervácia chýba alebo už nepatrí tomuto spracovaniu.")
        completed = {
            "schema_version": 1,
            "key": key,
            "state": "completed",
            "owner": owner,
            "result": result,
        }
        self._zapis(path, completed)
        verified = self.nacitaj(key)
        if not verified or verified.get("state") != "completed" or verified.get("owner") != owner or verified.get("result") != result:
            raise IdempotencyCriticalError("Dokončený výsledok idempotency sa nepodarilo overiť po zápise.")

    def _zapis(self, path: Path, value: dict[str, Any]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, temp_name = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(value, f, ensure_ascii=False, sort_keys=True)
                f.flush()
                os.fsync(f.fileno())
            os.replace(temp_name, path)
            dir_fd = os.open(str(path.parent), os.O_DIRECTORY)
            try:
                os.fsync(dir_fd)
            finally:
                os.close(dir_fd)
        except Exception:
            try:
                os.close(fd)
            except OSError:
                pass
            try:
                os.unlink(temp_name)
            except OSError:
                pass
            raise
