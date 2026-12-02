"""Pracovná pamäť s obmedzenou kapacitou."""
from __future__ import annotations

import threading
from collections import OrderedDict
from typing import Any

from jadro.spolocne.kontrakty import novy_id, teraz_iso
from pamat.rozhranie.modely import ZaznamPamate, TypPamate, VysledokVyhladavania
from pamat.rozhranie.rozhrania import RozhraniePracovnejPamate


class PracovnaPamat(RozhraniePracovnejPamate):
    def __init__(self, kapacita: int = 50) -> None:
        self.kapacita = max(1, int(kapacita))
        self._zaznamy: OrderedDict[str, ZaznamPamate] = OrderedDict()
        # Kontext je oddelený podľa relácie, aby nedochádzalo k úniku medzi reláciami.
        self._kontexty: dict[str, dict[str, Any]] = {}
        self._globalny_kontext: dict[str, Any] = {}
        self._lock = threading.RLock()

    def _uvolni(self) -> None:
        while len(self._zaznamy) > self.kapacita:
            self._zaznamy.popitem(last=False)

    def uloz(self, zaznam: ZaznamPamate) -> ZaznamPamate:
        if zaznam.typ != TypPamate.PRACOVNA.value:
            zaznam = ZaznamPamate(
                identifikator=zaznam.identifikator,
                typ=TypPamate.PRACOVNA.value,
                obsah=zaznam.obsah,
                metadata=dict(zaznam.metadata),
                povod=zaznam.povod,
                doveryhodnost=zaznam.doveryhodnost,
                cas_vytvorenia=zaznam.cas_vytvorenia,
                cas_aktualizacie=teraz_iso(),
                korelacny_identifikator=zaznam.korelacny_identifikator,
                aktivny=zaznam.aktivny,
            )
        with self._lock:
            self._zaznamy[zaznam.identifikator] = zaznam
            self._zaznamy.move_to_end(zaznam.identifikator)
            self._uvolni()
        return zaznam

    def nacitaj(self, identifikator: str) -> ZaznamPamate | None:
        with self._lock:
            z = self._zaznamy.get(identifikator)
            if z:
                self._zaznamy.move_to_end(identifikator)
            return z

    def vyhladaj(self, dotaz: str, limit: int = 10, **filtre: Any) -> VysledokVyhladavania:
        q = (dotaz or "").lower()
        vysledky = []
        with self._lock:
            zaznamy = list(self._zaznamy.values())
        for z in reversed(zaznamy):
            if not z.aktivny:
                continue
            if q and q not in z.obsah.lower():
                continue
            ok = True
            for k, v in filtre.items():
                if z.metadata.get(k) != v:
                    ok = False
                    break
            if ok:
                vysledky.append(z)
            if len(vysledky) >= limit:
                break
        return VysledokVyhladavania(zaznamy=vysledky, pocet=len(vysledky))

    def _kluc_relacie(self, relacia_id: str | None) -> str:
        return relacia_id or "_global"

    def nastav_kontext(self, kluc: str, hodnota: Any, relacia_id: str | None = None) -> None:
        rid = self._kluc_relacie(relacia_id)
        with self._lock:
            self._kontexty.setdefault(rid, {})[kluc] = hodnota
            if rid == "_global":
                self._globalny_kontext[kluc] = hodnota

    def ziskaj_kontext(self, kluc: str, predvolene: Any = None, relacia_id: str | None = None) -> Any:
        with self._lock:
            return self._kontexty.get(self._kluc_relacie(relacia_id), {}).get(kluc, predvolene)

    def vymaz_kontext(self, relacia_id: str | None = None) -> None:
        """Vymaže kontext. Bez relacia_id vymaže iba globálny kontext, nie relácie."""
        with self._lock:
            if relacia_id is None:
                self._kontexty.pop("_global", None)
                self._globalny_kontext.clear()
                return
            rid = self._kluc_relacie(relacia_id)
            self._kontexty.pop(rid, None)
            if rid == "_global":
                self._globalny_kontext.clear()

    def vymaz_vsetky_kontexty(self) -> None:
        """Explicitné vymazanie všetkých kontextov vrátane relácií."""
        with self._lock:
            self._kontexty.clear()
            self._globalny_kontext.clear()

    def kontext_pre_relaciu(self, relacia_id: str | None = None) -> dict[str, Any]:
        with self._lock:
            if relacia_id is None:
                return dict(self._globalny_kontext)
            return dict(self._kontexty.get(self._kluc_relacie(relacia_id), {}))

    @property
    def kontext(self) -> dict[str, Any]:
        # Spätná kompatibilita: globálny kontext bez relácie.
        with self._lock:
            return dict(self._globalny_kontext)

    @property
    def velkost(self) -> int:
        with self._lock:
            return len(self._zaznamy)

    def vycisti(self) -> None:
        with self._lock:
            self._zaznamy.clear()
