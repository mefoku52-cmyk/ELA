"""Pracovná pamäť s obmedzenou kapacitou."""
from __future__ import annotations

from collections import OrderedDict
from typing import Any

from jadro.spolocne.kontrakty import novy_id, teraz_iso
from pamat.rozhranie.modely import ZaznamPamate, TypPamate, VysledokVyhladavania
from pamat.rozhranie.rozhrania import RozhraniePracovnejPamate


class PracovnaPamat(RozhraniePracovnejPamate):
    def __init__(self, kapacita: int = 50) -> None:
        self.kapacita = max(1, int(kapacita))
        self._zaznamy: OrderedDict[str, ZaznamPamate] = OrderedDict()
        self._kontext: dict[str, Any] = {}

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
        self._zaznamy[zaznam.identifikator] = zaznam
        self._zaznamy.move_to_end(zaznam.identifikator)
        self._uvolni()
        return zaznam

    def nacitaj(self, identifikator: str) -> ZaznamPamate | None:
        z = self._zaznamy.get(identifikator)
        if z:
            self._zaznamy.move_to_end(identifikator)
        return z

    def vyhladaj(self, dotaz: str, limit: int = 10, **filtre: Any) -> VysledokVyhladavania:
        q = (dotaz or "").lower()
        vysledky = []
        for z in reversed(self._zaznamy.values()):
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

    def nastav_kontext(self, kluc: str, hodnota: Any) -> None:
        self._kontext[kluc] = hodnota

    def ziskaj_kontext(self, kluc: str, predvolene: Any = None) -> Any:
        return self._kontext.get(kluc, predvolene)

    def vymaz_kontext(self) -> None:
        self._kontext.clear()

    @property
    def kontext(self) -> dict[str, Any]:
        return dict(self._kontext)

    @property
    def velkost(self) -> int:
        return len(self._zaznamy)

    def vycisti(self) -> None:
        self._zaznamy.clear()
