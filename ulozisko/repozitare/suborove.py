from __future__ import annotations

import copy
import json
import os
import shutil
import tempfile
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterator

from pamat.rozhranie.modely import ZaznamPamate


class ChybaUloziskaPamate(Exception):
    """Chyba pri čítaní alebo ukladaní dlhodobej pamäte."""


_LOCKS_GUARD = threading.Lock()
_LOCKS: dict[str, threading.RLock] = {}


def _lock_pre(cesta: Path) -> threading.RLock:
    key = str(cesta.resolve())
    with _LOCKS_GUARD:
        return _LOCKS.setdefault(key, threading.RLock())


def _teraz() -> str:
    return datetime.now(timezone.utc).isoformat()


def _ako_zaznam(data: dict[str, Any]) -> ZaznamPamate:
    return ZaznamPamate(
        identifikator=str(data.get("identifikator", "")),
        typ=str(data.get("typ", "")),
        obsah=str(data.get("obsah", "")),
        metadata=dict(data.get("metadata") or {}),
        povod=str(data.get("povod", "neznamy")),
        doveryhodnost=float(data.get("doveryhodnost", 0.5)),
        cas_vytvorenia=str(data.get("cas_vytvorenia") or _teraz()),
        cas_aktualizacie=str(data.get("cas_aktualizacie") or _teraz()),
        korelacny_identifikator=data.get("korelacny_identifikator"),
        aktivny=bool(data.get("aktivny", True)),
    )


class VyhladajVysledok:
    """Výsledok vyhľadávania v dlhodobej pamäti."""

    def __init__(self, zaznamy: list[ZaznamPamate] | None = None):
        self.zaznamy = zaznamy or []
        self.pocet = len(self.zaznamy)


class SuboroveUlozisko:
    """Kompatibilná vrstva nad dátami repozitára."""

    def __init__(self, data: dict[str, dict[str, Any]], uloz: Callable[[Callable[[dict[str, Any]], Any] | None], Any] | None = None) -> None:
        self._data = data
        self._uloz_callback = uloz

    def uloz(self, z: Any) -> None:
        if isinstance(z, ZaznamPamate):
            ident = z.identifikator
            record = z.ako_slovnik()
        else:
            ident = str(z.get("identifikator") or "")
            if not ident:
                raise ValueError("identifikator_required")
            record = copy.deepcopy(z)
        if self._uloz_callback:
            self._uloz_callback(lambda wrapper: wrapper["zaznamy"].__setitem__(ident, copy.deepcopy(record)))
        else:
            self._data[ident] = record

    def uprav_atomicky(self, funkcia: Callable[[dict[str, Any]], Any]) -> Any:
        if not self._uloz_callback:
            raise ChybaUloziskaPamate("atomic_update_unavailable")
        return self._uloz_callback(funkcia)

    # Zachovanie starej chybne pomenovanej metódy kvôli spätnej kompatibilite.
    upgrad_atomicky = uprav_atomicky


class DlhodobaPamatRepo:
    """Dlhodobá JSON pamäť s atomickým zápisom a obnovou zo zálohy."""

    def __init__(self, cesta: str | Path) -> None:
        self.cesta = Path(cesta)
        self.cesta.parent.mkdir(parents=True, exist_ok=True)
        self.zaloha = self.cesta.with_suffix(self.cesta.suffix + ".bak")
        self._lock = _lock_pre(self.cesta)
        self._data = self._nacitaj_disk()

    @contextmanager
    def _zamknute(self) -> Iterator[None]:
        with self._lock:
            lock_path = self.cesta.with_suffix(self.cesta.suffix + ".lock")
            lock_path.parent.mkdir(parents=True, exist_ok=True)
            with lock_path.open("a+b") as lock_file:
                try:
                    import fcntl
                    fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
                except ImportError:
                    pass
                try:
                    yield
                finally:
                    try:
                        import fcntl
                        fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)
                    except ImportError:
                        pass

    @staticmethod
    def _dekoduj(raw: str, cesta: Path) -> dict[str, dict[str, Any]]:
        try:
            loaded = json.loads(raw)
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise ChybaUloziskaPamate(f"poškodený_json:{cesta}") from exc
        if not isinstance(loaded, dict):
            raise ChybaUloziskaPamate(f"neplatny_format:{cesta}")
        records = loaded.get("zaznamy") if "zaznamy" in loaded else loaded
        if not isinstance(records, dict):
            raise ChybaUloziskaPamate(f"neplatne_zaznamy:{cesta}")
        if any(not isinstance(v, dict) for v in records.values()):
            raise ChybaUloziskaPamate(f"neplatny_zaznam:{cesta}")
        return copy.deepcopy(records)

    def _nacitaj_disk(self) -> dict[str, dict[str, Any]]:
        with self._zamknute():
            if not self.cesta.exists():
                return {}
            try:
                return self._dekoduj(self.cesta.read_text(encoding="utf-8"), self.cesta)
            except (ChybaUloziskaPamate, OSError) as primary_error:
                if not self.zaloha.is_file():
                    raise ChybaUloziskaPamate(f"nacitanie_zlyhalo:{self.cesta}") from primary_error
                try:
                    records = self._dekoduj(self.zaloha.read_text(encoding="utf-8"), self.zaloha)
                except (ChybaUloziskaPamate, OSError) as backup_error:
                    raise ChybaUloziskaPamate(f"hlavny_subor_aj_zaloha_poskodene:{self.cesta}") from backup_error
                self._zapis_disk(records, make_backup=False)
                return records

    def _nacitaj_aktualne(self) -> dict[str, dict[str, Any]]:
        if not self.cesta.exists():
            return {}
        return self._dekoduj(self.cesta.read_text(encoding="utf-8"), self.cesta)

    def _zapis_disk(self, records: dict[str, dict[str, Any]], *, make_backup: bool = True) -> None:
        self.cesta.parent.mkdir(parents=True, exist_ok=True)
        fd, temp_name = tempfile.mkstemp(prefix=f".{self.cesta.name}.", suffix=".tmp", dir=self.cesta.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump({"zaznamy": records}, stream, ensure_ascii=False, indent=2, sort_keys=True)
                stream.flush()
                os.fsync(stream.fileno())
            if make_backup:
                if self.cesta.is_file():
                    shutil.copy2(self.cesta, self.zaloha)
                else:
                    shutil.copy2(temp_name, self.zaloha)
            os.replace(temp_name, self.cesta)
            try:
                dir_fd = os.open(self.cesta.parent, os.O_RDONLY)
                try:
                    os.fsync(dir_fd)
                finally:
                    os.close(dir_fd)
            except OSError:
                pass
        finally:
            try:
                os.unlink(temp_name)
            except FileNotFoundError:
                pass

    @property
    def _ulozisko(self) -> SuboroveUlozisko:
        def save_or_update(mutator: Callable[[dict[str, Any]], Any] | None = None) -> Any:
            with self._zamknute():
                current = self._nacitaj_aktualne()
                candidate = copy.deepcopy(current)
                result = None
                if mutator is not None:
                    result = mutator({"zaznamy": candidate})
                self._zapis_disk(candidate)
                self._data = candidate
                return result
        return SuboroveUlozisko(self._data, uloz=save_or_update)

    @_ulozisko.setter
    def _ulozisko(self, value: SuboroveUlozisko) -> None:
        incoming = value._data if hasattr(value, "_data") else value
        if isinstance(incoming, dict) and "zaznamy" in incoming:
            incoming = incoming["zaznamy"]
        if not isinstance(incoming, dict):
            raise TypeError("invalid_storage_data")
        self._data = copy.deepcopy(incoming)
        with self._zamknute():
            self._zapis_disk(self._data)

    def _zmen(self, mutator: Callable[[dict[str, dict[str, Any]]], Any]) -> Any:
        with self._zamknute():
            current = self._nacitaj_aktualne()
            candidate = copy.deepcopy(current)
            result = mutator(candidate)
            self._zapis_disk(candidate)
            self._data = candidate
            return result

    @staticmethod
    def _normalizuj_zaznam(z: Any) -> dict[str, Any]:
        if isinstance(z, ZaznamPamate):
            return z.ako_slovnik()
        if isinstance(z, dict):
            return copy.deepcopy(z)
        if hasattr(z, "ako_slovnik"):
            return z.ako_slovnik()
        raise TypeError("unsupported_memory_record")

    def nacitaj(self, identifikator: str) -> ZaznamPamate | None:
        with self._zamknute():
            data = self._nacitaj_aktualne().get(identifikator)
            self._data = self._nacitaj_aktualne()
        if not data or "obsah" not in data:
            return None
        return _ako_zaznam(data)

    def uloz(self, z: Any) -> ZaznamPamate:
        incoming = self._normalizuj_zaznam(z)
        ident = str(incoming.get("identifikator") or "")
        if not ident:
            raise ValueError("identifikator_required")
        typ = str(incoming.get("typ", ""))
        obsah = str(incoming.get("obsah", ""))

        def mutate(records: dict[str, dict[str, Any]]) -> str:
            for old_id, old in records.items():
                if old.get("typ") == typ and old.get("obsah") == obsah and old.get("aktivny", True):
                    merged = dict(old)
                    merged.update(incoming)
                    merged["identifikator"] = old_id
                    merged["cas_vytvorenia"] = old.get("cas_vytvorenia", incoming.get("cas_vytvorenia", _teraz()))
                    merged["cas_aktualizacie"] = _teraz()
                    records[old_id] = merged
                    return old_id
            incoming.setdefault("cas_vytvorenia", _teraz())
            incoming["cas_aktualizacie"] = _teraz()
            incoming.setdefault("aktivny", True)
            records[ident] = incoming
            return ident

        stored_id = self._zmen(mutate)
        record = self.nacitaj(stored_id)
        assert record is not None
        return record

    def zapis(self, udalost: Any) -> Any:
        data = self._normalizuj_zaznam(udalost)
        ident = str(data.get("identifikator") or "")
        if not ident:
            raise ValueError("identifikator_required")
        self._zmen(lambda records: records.__setitem__(ident, data))
        return udalost

    def vyhladaj(self, dotaz: str, limit: int = 5, typ: str | None = None) -> VyhladajVysledok:
        if limit < 0:
            raise ValueError("limit_must_be_nonnegative")
        query = (dotaz or "").casefold().strip()
        with self._zamknute():
            records = self._nacitaj_aktualne()
            self._data = records
        found: list[ZaznamPamate] = []
        for data in records.values():
            if not data.get("aktivny", True):
                continue
            if typ is not None and str(data.get("typ", "")).casefold() != typ.casefold():
                continue
            haystack = json.dumps(data, ensure_ascii=False, sort_keys=True).casefold()
            if query and query not in haystack:
                continue
            if "obsah" in data:
                found.append(_ako_zaznam(data))
        return VyhladajVysledok(found[:limit])

    def aktualizuj(self, identifikator: str, **zmeny: Any) -> ZaznamPamate | None:
        allowed = {"typ", "obsah", "metadata", "povod", "doveryhodnost", "korelacny_identifikator", "aktivny"}
        unknown = set(zmeny) - allowed
        if unknown:
            raise ValueError(f"unsupported_fields:{','.join(sorted(unknown))}")

        def mutate(records: dict[str, dict[str, Any]]) -> bool:
            data = records.get(identifikator)
            if not data:
                return False
            data.update(copy.deepcopy(zmeny))
            data["cas_aktualizacie"] = _teraz()
            return True

        if not self._zmen(mutate):
            return None
        return self.nacitaj(identifikator)

    def deaktivuj(self, identifikator: str, dovod: str = "") -> bool:
        def mutate(records: dict[str, dict[str, Any]]) -> bool:
            data = records.get(identifikator)
            if not data:
                return False
            data["aktivny"] = False
            metadata = dict(data.get("metadata") or {})
            metadata["dovod_deaktivacie"] = dovod
            data["metadata"] = metadata
            data["cas_aktualizacie"] = _teraz()
            return True
        return bool(self._zmen(mutate))

    def vyhladaj_podle_identifikatora(self, identifikator: str) -> ZaznamPamate | None:
        return self.nacitaj(identifikator)

    def vyhladaj_vsetky(self) -> list[ZaznamPamate]:
        return self.vyhladaj("", limit=10**9).zaznamy
