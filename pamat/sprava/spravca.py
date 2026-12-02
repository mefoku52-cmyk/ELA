"""Správca pamäte prepája pracovnú a dlhodobú pamäť."""
from __future__ import annotations

import threading
from pathlib import Path
from typing import Any

from jadro.spolocne.kontrakty import novy_id, teraz_iso
from jadro.spolocne.udalosti import SberacUdalosti
from pamat.pracovna.pamat import PracovnaPamat
from pamat.rozhranie.modely import ZaznamPamate, TypPamate
from ulozisko.repozitare.suborove import DlhodobaPamatRepo


class _VypnutaDlhodobaPamat:
    """Bezpečný no-op fallback pri vypnutej alebo degradovanej dlhodobej pamäti."""

    def __init__(self, dovod: str = "dlhodoba_pamat_vypnuta") -> None:
        self.dovod = dovod

    def uloz(self, zaznam: ZaznamPamate) -> ZaznamPamate:
        return zaznam

    def nacitaj(self, identifikator: str) -> ZaznamPamate | None:
        return None

    def vyhladaj(self, dotaz: str = "", limit: int = 10, typ: str | None = None):
        from pamat.rozhranie.modely import VysledokVyhladavania
        return VysledokVyhladavania(zaznamy=[], pocet=0)

    def aktualizuj(self, identifikator: str, **zmeny: Any) -> ZaznamPamate | None:
        return None

    def deaktivuj(self, identifikator: str, dovod: str = "") -> bool:
        return False

    def vyhladaj_idempotentny_vysledok(self, idempotency_key: str):
        return None


class SpravcaPamate:
    def __init__(self, koren: Path, udalosti: SberacUdalosti | None = None, testovaci_rezim: bool = False, dlhodoba_povolena: bool | None = None, dlhodoba_pamat_povolena: bool | None = None) -> None:
        self.udalosti = udalosti or SberacUdalosti()
        self.pracovna = PracovnaPamat(kapacita=50)
        if dlhodoba_pamat_povolena is not None:
            dlhodoba_povolena = dlhodoba_pamat_povolena
        self.dlhodoba_povolena = bool(testovaci_rezim if dlhodoba_povolena is None else dlhodoba_povolena)
        self.dlhodoba_stav = "vypnuta" if not self.dlhodoba_povolena else "ok"
        self.dlhodoba_chyba: str | None = None
        self._lock = threading.RLock()
        # Testovacie dáta izolované
        sub = "dlhodoba_pamat_test.json" if testovaci_rezim else "dlhodoba_pamat.json"
        self._cesta_dlhodoba = koren / "ulozisko" / "data" / sub
        self.dlhodoba = self._inicializuj_dlhodobu()

    def _inicializuj_dlhodobu(self):
        if not self.dlhodoba_povolena:
            return _VypnutaDlhodobaPamat("dlhodoba_pamat_vypnuta")
        try:
            repo = DlhodobaPamatRepo(self._cesta_dlhodoba)
            self.dlhodoba_stav = "ok"
            self.dlhodoba_chyba = None
            return repo
        except Exception as exc:
            # Bezpečné zlyhanie: poškodené dáta sa neprepíšu, systém zostane spustiteľný v degradovanom režime.
            self.dlhodoba_stav = "degradovana"
            self.dlhodoba_chyba = f"{type(exc).__name__}: {exc}"
            self.udalosti.zapis("pamat.dlhodoba.chyba", "spravca_pamate", chyba=self.dlhodoba_chyba, cesta=str(self._cesta_dlhodoba))
            return _VypnutaDlhodobaPamat("dlhodoba_pamat_degradovana")

    def zaznamenaj_pracovne(self, obsah: str, metadata: dict[str, Any] | None = None, korelacny_id: str | None = None, relacia_id: str | None = None) -> ZaznamPamate:
        meta = dict(metadata or {})
        if relacia_id:
            meta.setdefault("relacia_id", relacia_id)
        z = ZaznamPamate(
            identifikator=novy_id("wm"),
            typ=TypPamate.PRACOVNA.value,
            obsah=obsah,
            metadata=meta,
            povod="pracovna_pamat",
            doveryhodnost=0.8,
            korelacny_identifikator=korelacny_id,
        )
        self.pracovna.uloz(z)
        self.udalosti.zapis("pamat.pracovna.uloz", "spravca_pamate", zaznam_id=z.identifikator, relacia_id=relacia_id)
        return z

    def uloz_dlhodobo(self, typ: str, obsah: str, metadata: dict[str, Any] | None = None, povod: str = "system", doveryhodnost: float = 0.7, korelacny_id: str | None = None) -> ZaznamPamate | None:
        z = ZaznamPamate(
            identifikator=novy_id("lm"),
            typ=typ,
            obsah=obsah,
            metadata=dict(metadata or {}),
            povod=povod,
            doveryhodnost=doveryhodnost,
            korelacny_identifikator=korelacny_id,
        )
        with self._lock:
            povolena = self.dlhodoba_povolena
            stav = self.dlhodoba_stav
            chyba = self.dlhodoba_chyba
            repo = self.dlhodoba
        if not povolena:
            self.udalosti.zapis("pamat.dlhodoba.preskocene", "spravca_pamate", zaznam_id=z.identifikator, typ_pamate=typ, dovod="dlhodoba_pamat_vypnuta")
            return None
        if stav != "ok":
            self.udalosti.zapis("pamat.dlhodoba.preskocene", "spravca_pamate", zaznam_id=z.identifikator, typ_pamate=typ, dovod=chyba or "dlhodoba_pamat_degradovana")
            return None
        try:
            ulozeny = repo.uloz(z)
        except Exception as exc:
            with self._lock:
                self.dlhodoba_stav = "degradovana"
                self.dlhodoba_chyba = f"{type(exc).__name__}: {exc}"
                self.dlhodoba = _VypnutaDlhodobaPamat("dlhodoba_pamat_degradovana")
            self.udalosti.zapis("pamat.dlhodoba.chyba", "spravca_pamate", chyba=self.dlhodoba_chyba, akcia="uloz")
            return None
        self.udalosti.zapis("pamat.dlhodoba.uloz", "spravca_pamate", zaznam_id=ulozeny.identifikator, typ_pamate=typ)
        return ulozeny

    def _tokeny(self, text: str) -> list[str]:
        raw = "".join(ch.lower() if ch.isalnum() else " " for ch in (text or ""))
        slova = [s for s in raw.split() if len(s) > 2]
        # zachovaj poradie, bez duplicit
        videne = set()
        out = []
        for s in slova:
            if s not in videne:
                videne.add(s)
                out.append(s)
        return out

    def vyhladaj_relevantne_skusenosti(self, dotaz: str, limit: int = 5) -> list[ZaznamPamate]:
        """Načíta relevantné dlhodobé skúsenosti z perzistencie (naprieč reláciami)."""
        with self._lock:
            povolena = self.dlhodoba_povolena
            stav = self.dlhodoba_stav
            repo = self.dlhodoba
        if not povolena or stav != "ok":
            return []
        tokeny = self._tokeny(dotaz)
        kandidati: list[ZaznamPamate] = []
        videne_id: set[str] = set()

        def pridaj(zoznam: list) -> None:
            for z in zoznam:
                if isinstance(z, dict):
                    zz = ZaznamPamate(
                        identifikator=z.get("identifikator", ""),
                        typ=z.get("typ", ""),
                        obsah=z.get("obsah", ""),
                        metadata=z.get("metadata", {}),
                        povod=z.get("povod", "neznamy"),
                        doveryhodnost=float(z.get("doveryhodnost", 0.5)),
                        korelacny_identifikator=z.get("korelacny_identifikator"),
                        cas_vytvorenia=z.get("cas_vytvorenia", teraz_iso()),
                        cas_aktualizacie=z.get("cas_aktualizacie", teraz_iso()),
                        aktivny=z.get("aktivny", True),
                    )
                else:
                    zz = z
                if zz.identifikator in videne_id or not zz.aktivny:
                    continue
                videne_id.add(zz.identifikator)
                kandidati.append(zz)

        try:
            # 1) podľa celého dotazu
            if dotaz and dotaz.strip():
                pridaj(repo.vyhladaj(dotaz.strip(), limit=max(10, limit * 3)).zaznamy)
            # 2) podľa kľúčových tokenov
            for t in tokeny[:5]:
                pridaj(repo.vyhladaj(t, limit=max(5, limit * 2)).zaznamy)
            # 3) fallback: posledné relevantné epizódy/poznatky ak nič nenájdené
            if not kandidati:
                for typ in (TypPamate.SEMANTICKA.value, TypPamate.EPIZODICKA.value, TypPamate.PROCEDURALNA.value):
                    pridaj(repo.vyhladaj("", limit=limit, typ=typ).zaznamy)
        except Exception as exc:
            with self._lock:
                self.dlhodoba_stav = "degradovana"
                self.dlhodoba_chyba = f"{type(exc).__name__}: {exc}"
                self.dlhodoba = _VypnutaDlhodobaPamat("dlhodoba_pamat_degradovana")
            self.udalosti.zapis("pamat.dlhodoba.chyba", "spravca_pamate", chyba=self.dlhodoba_chyba, akcia="vyhladaj_relevantne")
            return []

        def skore(z: ZaznamPamate) -> tuple:
            obsah_l = (z.obsah or "").lower()
            zhody = sum(1 for t in tokeny if t in obsah_l)
            stav = str((z.metadata or {}).get("stav_poznatku", ""))
            # potvrdené > konfliktné/hypotézy > spochybnené (ale všetky rozlíšiteľné a dostupné)
            if stav == "potvrdene":
                stav_sk = 3
            elif stav in ("konfliktny", "hypoteza", "navrh", ""):
                stav_sk = 2
            else:
                stav_sk = 1
            # preferuj semantické/procedurálne poznatky a novšie
            typ_sk = 1 if z.typ in (TypPamate.SEMANTICKA.value, TypPamate.PROCEDURALNA.value) else 0
            return (zhody, stav_sk, float(z.doveryhodnost or 0.0), typ_sk, z.cas_aktualizacie or "")

        kandidati.sort(key=skore, reverse=True)
        vybrane = kandidati[: max(0, int(limit))]

        # doplň explicitne protichodné skúsenosti k vybraným (ak existujú)
        doplnene: list[ZaznamPamate] = list(vybrane)
        videne_vyber = {z.identifikator for z in doplnene}
        for z in list(vybrane):
            stav = (z.metadata or {}).get("stav_poznatku")
            if stav in ("konfliktny", "spochybnene"):
                for t in tokeny[:3]:
                    for alt_dict in self.dlhodoba.vyhladaj(t, limit=5).zaznamy:
                        if isinstance(alt_dict, dict):
                            alt = ZaznamPamate(
                                identifikator=alt_dict.get("identifikator", ""),
                                typ=alt_dict.get("typ", ""),
                                obsah=alt_dict.get("obsah", ""),
                                metadata=alt_dict.get("metadata", {}),
                                povod=alt_dict.get("povod", "neznamy"),
                                doveryhodnost=float(alt_dict.get("doveryhodnost", 0.5)),
                                korelacny_identifikator=alt_dict.get("korelacny_identifikator"),
                                cas_vytvorenia=alt_dict.get("cas_vytvorenia", teraz_iso()),
                                cas_aktualizacie=alt_dict.get("cas_aktualizacie", teraz_iso()),
                                aktivny=alt_dict.get("aktivny", True),
                            )
                        else:
                            alt = alt_dict
                        if alt.identifikator in videne_vyber:
                            continue
                        if (alt.metadata or {}).get("stav_poznatku") == "potvrdene":
                            doplnene.append(alt)
                            videne_vyber.add(alt.identifikator)
                            break
        return doplnene[: max(limit, len(vybrane))]

    def kontext_pre_spracovanie(self, dotaz: str = "", relacia_id: str | None = None) -> dict[str, Any]:
        filtre = {"relacia_id": relacia_id} if relacia_id else {}
        posledne = self.pracovna.vyhladaj("", limit=5, **filtre)
        temy = [z.obsah[:80] for z in posledne.zaznamy]
        with self._lock:
            povolena = self.dlhodoba_povolena
            stav = self.dlhodoba_stav
            chyba = self.dlhodoba_chyba
        relevantne = self.vyhladaj_relevantne_skusenosti(dotaz, limit=5) if (povolena and dotaz and dotaz.strip()) else []
        skusenosti_ctx = []
        for z in relevantne:
            skusenosti_ctx.append(
                {
                    "id": z.identifikator,
                    "typ": z.typ,
                    "obsah": z.obsah[:200],
                    "stav_poznatku": (z.metadata or {}).get("stav_poznatku", "neznamy"),
                    "doveryhodnost": z.doveryhodnost,
                    "povod": z.povod,
                    "cas_aktualizacie": z.cas_aktualizacie,
                }
            )
        relacny_kontext = self.pracovna.kontext_pre_relaciu(relacia_id)
        return {
            "pracovna_velkost": self.pracovna.velkost,
            "posledne_temy": " | ".join(temy) if temy else "",
            "kontext": relacny_kontext,
            "kontext_relacie": relacny_kontext,
            "relevantne_skusenosti": skusenosti_ctx,
            "pocet_relevantnych_skusenosti": len(skusenosti_ctx),
            "dlhodoba_pamat_povolena": povolena,
            "dlhodoba_pamat_stav": stav,
            "dlhodoba_pamat_chyba": chyba,
            "relacia_id": relacia_id,
        }

    def vyhladaj_dlhodobo(self, dotaz: str, limit: int = 5) -> list[ZaznamPamate]:
        if not self.dlhodoba_povolena or self.dlhodoba_stav != "ok":
            return []
        try:
            return self.dlhodoba.vyhladaj(dotaz, limit=limit).zaznamy
        except Exception as exc:
            self.dlhodoba_stav = "degradovana"
            self.dlhodoba_chyba = f"{type(exc).__name__}: {exc}"
            self.udalosti.zapis("pamat.dlhodoba.chyba", "spravca_pamate", chyba=self.dlhodoba_chyba, akcia="vyhladaj")
            self.dlhodoba = _VypnutaDlhodobaPamat("dlhodoba_pamat_degradovana")
            return []
