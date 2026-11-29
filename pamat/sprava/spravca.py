"""Správca pamäte prepája pracovnú a dlhodobú pamäť."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from jadro.spolocne.kontrakty import novy_id, teraz_iso
from jadro.spolocne.udalosti import SberacUdalosti
from pamat.pracovna.pamat import PracovnaPamat
from pamat.rozhranie.modely import ZaznamPamate, TypPamate
from ulozisko.repozitare.suborove import DlhodobaPamatRepo, VyhladajVysledok


class VypnutaDlhodobaPamat:
    """Null object: pri vypnutej pamäti sa súbor ani nenačíta."""

    def vyhladaj(self, dotaz: str, limit: int = 5, typ: str | None = None) -> VyhladajVysledok:
        return VyhladajVysledok([])

    def nacitaj(self, identifikator: str):
        return None

    def uloz(self, zaznam: Any):
        raise PermissionError("dlhodoba_pamat_vypnuta")

    def zapis(self, udalost: Any):
        raise PermissionError("dlhodoba_pamat_vypnuta")

    def aktualizuj(self, identifikator: str, **zmeny: Any):
        return None

    def deaktivuj(self, identifikator: str, dovod: str = "") -> bool:
        return False


class SpravcaPamate:
    def __init__(self, koren: Path, udalosti: SberacUdalosti | None = None, testovaci_rezim: bool = False, dlhodoba_pamat_povolena: bool | None = None) -> None:
        self.udalosti = udalosti or SberacUdalosti()
        self.pracovna = PracovnaPamat(kapacita=50)
        # Testovacie dáta izolované
        sub = "dlhodoba_pamat_test.json" if testovaci_rezim else "dlhodoba_pamat.json"
        self._cesta_dlhodoba = koren / "ulozisko" / "data" / sub
        # In tests use isolated persistence by default; production must opt in.
        self.dlhodoba_povolena = testovaci_rezim if dlhodoba_pamat_povolena is None else bool(dlhodoba_pamat_povolena)
        self.dlhodoba = DlhodobaPamatRepo(self._cesta_dlhodoba) if self.dlhodoba_povolena else VypnutaDlhodobaPamat()

    def zaznamenaj_pracovne(self, obsah: str, metadata: dict[str, Any] | None = None, korelacny_id: str | None = None) -> ZaznamPamate:
        z = ZaznamPamate(
            identifikator=novy_id("wm"),
            typ=TypPamate.PRACOVNA.value,
            obsah=obsah,
            metadata=dict(metadata or {}),
            povod="pracovna_pamat",
            doveryhodnost=0.8,
            korelacny_identifikator=korelacny_id,
        )
        self.pracovna.uloz(z)
        self.udalosti.zapis("pamat.pracovna.uloz", "spravca_pamate", zaznam_id=z.identifikator)
        return z

    def uloz_dlhodobo(self, typ: str, obsah: str, metadata: dict[str, Any] | None = None, povod: str = "system", doveryhodnost: float = 0.7, korelacny_id: str | None = None) -> ZaznamPamate:
        if not self.dlhodoba_povolena:
            raise PermissionError("dlhodoba_pamat_vypnuta")
        z = ZaznamPamate(
            identifikator=novy_id("lm"),
            typ=typ,
            obsah=obsah,
            metadata=dict(metadata or {}),
            povod=povod,
            doveryhodnost=doveryhodnost,
            korelacny_identifikator=korelacny_id,
        )
        ulozeny = self.dlhodoba.uloz(z)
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

        # 1) podľa celého dotazu
        if dotaz and dotaz.strip():
            pridaj(self.dlhodoba.vyhladaj(dotaz.strip(), limit=max(10, limit * 3)).zaznamy)
        # 2) podľa kľúčových tokenov
        for t in tokeny[:5]:
            pridaj(self.dlhodoba.vyhladaj(t, limit=max(5, limit * 2)).zaznamy)
        # 3) fallback: posledné relevantné epizódy/poznatky ak nič nenájdené
        if not kandidati:
            for typ in (TypPamate.SEMANTICKA.value, TypPamate.EPIZODICKA.value, TypPamate.PROCEDURALNA.value):
                pridaj(self.dlhodoba.vyhladaj("", limit=limit, typ=typ).zaznamy)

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

    def kontext_pre_spracovanie(self, dotaz: str = "") -> dict[str, Any]:
        posledne = self.pracovna.vyhladaj("", limit=5)
        temy = [z.obsah[:80] for z in posledne.zaznamy]
        relevantne = self.vyhladaj_relevantne_skusenosti(dotaz, limit=5) if (dotaz and dotaz.strip()) else []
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
        return {
            "pracovna_velkost": self.pracovna.velkost,
            "posledne_temy": " | ".join(temy) if temy else "",
            "kontext": self.pracovna.kontext,
            "relevantne_skusenosti": skusenosti_ctx,
            "pocet_relevantnych_skusenosti": len(skusenosti_ctx),
        }

    def vyhladaj_dlhodobo(self, dotaz: str, limit: int = 5) -> list[ZaznamPamate]:
        return self.dlhodoba.vyhladaj(dotaz, limit=limit).zaznamy
