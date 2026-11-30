"""Správa poznatkov – navrhy zlepšení a učenie zo spätnej väzby bez zmeny bezpečnostných pravidiel."""
from __future__ import annotations

import threading
from dataclasses import dataclass, field
from typing import Any

from jadro.spolocne.kontrakty import novy_id, teraz_iso
from pamat.rozhranie.modely import ZaznamPamate, TypPamate
from pamat.sprava.spravca import SpravcaPamate


@dataclass
class NavrhZlepsenia:
    identifikator: str
    popis: str
    stav: str = "navrh"  # navrh, schvalene, zamietnute
    povod: str = "evaluacia"
    cas: str = field(default_factory=teraz_iso)
    metadata: dict[str, Any] = field(default_factory=dict)
    perzistovane: bool = False
    ulozny_rezim: str = "procesny"  # procesny | dlhodoba_pamat
    poznatok_id: str | None = None


@dataclass
class VysledokUcenia:
    uspesne: bool
    sprava: str
    poznatok_id: str | None = None
    spatna_vazba_id: str | None = None
    konflikt: bool = False
    zamietnute: bool = False
    metadata: dict[str, Any] = field(default_factory=dict)


class SpravcaPoznatkov:
    """Ukladá poznatky a spracúva spätnú väzbu; nesmie meniť bezpečnosť/opravenia/vykonávací kód."""

    ZAKAZANE_OBLASTI = {"bezpecnost", "opravnenia", "executor", "politika", "schvalenie", "bezpecnostny_runtime"}

    def __init__(self, pamat: SpravcaPamate) -> None:
        self.pamat = pamat
        self._navrhy: list[NavrhZlepsenia] = []
        self._lock = threading.RLock()

    def _je_zakazana_oblast(self, oblast: str, obsah: str = "", metadata: dict[str, Any] | None = None) -> bool:
        text = f"{oblast} {obsah} {' '.join((metadata or {}).keys())} {' '.join(str(v) for v in (metadata or {}).values())}".lower()
        return any(z in text for z in self.ZAKAZANE_OBLASTI)

    def navrhni_zlepsenie(self, popis: str, oblast: str = "", metadata: dict[str, Any] | None = None) -> NavrhZlepsenia:
        meta = dict(metadata or {})
        meta["oblast"] = oblast
        meta.setdefault("stav_poznatku", "navrh")
        if self._je_zakazana_oblast(oblast, popis, meta):
            meta["upozornenie"] = "Zmena zakázanej oblasti vyžaduje explicitné schválenie mimo učenia."
            meta["bezpecnostne_zamietnute"] = True

        navrh_id = novy_id("navrh")
        ulozeny: ZaznamPamate | None = None
        if getattr(self.pamat, "dlhodoba_povolena", True):
            ulozeny = self.pamat.uloz_dlhodobo(
                typ="proceduralna",
                obsah=f"Návrh zlepšenia: {popis}",
                metadata={"navrh_id": navrh_id, "stav": "navrh", "oblast": oblast, **meta},
                povod="spravca_poznatkov",
                doveryhodnost=0.6,
            )

        perzistovane = ulozeny is not None
        ulozny_rezim = "dlhodoba_pamat" if perzistovane else "procesny"
        meta["perzistovane"] = perzistovane
        meta["ulozny_rezim"] = ulozny_rezim
        if perzistovane:
            meta["poznatok_id"] = ulozeny.identifikator
        else:
            meta["perzistencia_dovod"] = "dlhodoba_pamat_vypnuta" if not getattr(self.pamat, "dlhodoba_povolena", True) else "ulozenie_neuspesne"

        n = NavrhZlepsenia(
            navrh_id,
            popis,
            "navrh",
            metadata=meta,
            perzistovane=perzistovane,
            ulozny_rezim=ulozny_rezim,
            poznatok_id=ulozeny.identifikator if perzistovane else None,
        )
        with self._lock:
            self._navrhy.append(n)
        return n

    def uloz_poznatok(self, obsah: str, typ: str = TypPamate.SEMANTICKA.value, povod: str = "ucenie", metadata: dict[str, Any] | None = None, doveryhodnost: float = 0.6, stav_poznatku: str = "hypoteza") -> ZaznamPamate | None:
        meta = dict(metadata or {})
        meta.setdefault("stav_poznatku", stav_poznatku)
        meta.setdefault("historia_zmien", [])
        meta.setdefault("spatne_vazby", [])
        meta.setdefault("potvrdenia", 0)
        meta.setdefault("spochybnenia", 0)
        return self.pamat.uloz_dlhodobo(typ, obsah, meta, povod, doveryhodnost)

    def _najdi_relevantny_poznatok(self, ciel_id: str | None = None, kontext: str = "", typ: str | None = None) -> ZaznamPamate | None:
        if ciel_id:
            z = self.pamat.dlhodoba.nacitaj(ciel_id)
            if z and z.aktivny:
                return z
        if kontext:
            dotaz = " ".join([t for t in kontext.strip().split() if len(t) > 2][:5]) or kontext[:80]
            kandidati = self.pamat.vyhladaj_dlhodobo(dotaz, limit=10)
            if typ:
                kandidati = [k for k in kandidati if k.typ == typ]
            # preferuj procedurálne/semantické poznatky
            for k in kandidati:
                if k.aktivny and k.typ in (TypPamate.PROCEDURALNA.value, TypPamate.SEMANTICKA.value):
                    return k
            for k in kandidati:
                if k.aktivny:
                    return k
        return None

    def aplikuj_spatnu_vazbu(
        self,
        hodnotenie: str,
        komentar: str = "",
        ciel_id: str | None = None,
        kontext: str = "",
        dovod: str = "",
        metadata: dict[str, Any] | None = None,
    ) -> VysledokUcenia:
        meta = dict(metadata or {})
        if self._je_zakazana_oblast(meta.get("oblast", ""), komentar, meta):
            return VysledokUcenia(False, "Spätná väzba nesmie meniť bezpečnostnú politiku ani chránené oblasti.", zamietnute=True)

        if not getattr(self.pamat, "dlhodoba_povolena", True):
            return VysledokUcenia(
                False,
                "Dlhodobá pamäť je vypnutá; spätná väzba nebola perzistovaná.",
                poznatok_id=ciel_id,
                zamietnute=True,
                metadata={"dlhodoba_pamat_povolena": False, "perzistovane": False},
            )

        h = (hodnotenie or "").strip().lower()
        ciel = self._najdi_relevantny_poznatok(ciel_id=ciel_id, kontext=kontext)
        fb_id = novy_id("fb")
        zaznam_fb = {
            "id": fb_id,
            "hodnotenie": h,
            "komentar": komentar,
            "dovod": dovod or komentar,
            "cas": teraz_iso(),
            "ciel_id": ciel_id or (ciel.identifikator if ciel else None),
            "idempotency_key": meta.get("idempotency_key"),
        }
        idempotency_key = meta.get("idempotency_key")
        if idempotency_key and ciel is not None:
            for exist in list((ciel.metadata or {}).get("spatne_vazby") or []):
                if isinstance(exist, dict) and exist.get("idempotency_key") == idempotency_key:
                    return VysledokUcenia(True, "Spätná väzba už bola spracovaná.", poznatok_id=ciel.identifikator, spatna_vazba_id=exist.get("id"), metadata={"duplicitna": True, "idempotency_key": idempotency_key})

        # Ak cieľ neexistuje, vytvor nový poznatok/hypotézu z kontextu (bez mazania existujúcich)
        if ciel is None:
            # idempotencia aj pre novovytvorený poznatok bez ciel_id
            if idempotency_key and kontext:
                kandidati = self.pamat.vyhladaj_dlhodobo(kontext[:80], limit=10)
                for k in kandidati:
                    for exist in list((k.metadata or {}).get("spatne_vazby") or []):
                        if isinstance(exist, dict) and exist.get("idempotency_key") == idempotency_key:
                            return VysledokUcenia(True, "Spätná väzba už bola spracovaná.", poznatok_id=k.identifikator, spatna_vazba_id=exist.get("id"), metadata={"duplicitna": True, "idempotency_key": idempotency_key})
            obsah = f"Poznatok zo spätnej väzby: {kontext or komentar or 'bez kontextu'}"[:500]
            novy_meta = {
                "stav_poznatku": "potvrdene" if h in ("pozitivne", "positive", "kladne") else ("spochybnene" if h in ("negativne", "negative", "zaporne") else "hypoteza"),
                "historia_zmien": [{"cas": teraz_iso(), "typ": "vytvorenie", "hodnotenie": h, "dovod": dovod or komentar, "idempotency_key": idempotency_key}],
                "spatne_vazby": [zaznam_fb],
                "potvrdenia": 1 if h in ("pozitivne", "positive", "kladne") else 0,
                "spochybnenia": 1 if h in ("negativne", "negative", "zaporne") else 0,
                "zdroj_kontext": kontext[:300],
            }
            novy = self.pamat.uloz_dlhodobo(TypPamate.SEMANTICKA.value, obsah, novy_meta, "spatna_vazba", 0.65 if h in ("pozitivne", "positive", "kladne") else 0.45)
            if novy is None:
                return VysledokUcenia(False, "Dlhodobá pamäť je vypnutá; poznatok nebol vytvorený.", spatna_vazba_id=fb_id, zamietnute=True, metadata={"dlhodoba_pamat_povolena": False, "perzistovane": False})
            return VysledokUcenia(True, "Vytvorený poznatok zo spätnej väzby.", poznatok_id=novy.identifikator, spatna_vazba_id=fb_id, metadata={"vytvoreny": True})

        # Aktualizácia existujúceho poznatku bez straty histórie
        aktualny = self.pamat.dlhodoba.nacitaj(ciel.identifikator)
        if not aktualny:
            return VysledokUcenia(False, "Cieľový poznatok sa nenašiel.")

        m = dict(aktualny.metadata)
        historia = list(m.get("historia_zmien") or [])
        spatne = list(m.get("spatne_vazby") or [])
        spatne.append(zaznam_fb)
        stary_stav = m.get("stav_poznatku", "hypoteza")
        stara_dov = float(aktualny.doveryhodnost)

        konflikt = False
        if h in ("pozitivne", "positive", "kladne"):
            m["potvrdenia"] = int(m.get("potvrdenia", 0)) + 1
            nova_dov = min(0.99, stara_dov + 0.1)
            novy_stav = "potvrdene"
            if int(m.get("spochybnenia", 0)) > 0:
                konflikt = True
                novy_stav = "konfliktny"
        elif h in ("negativne", "negative", "zaporne"):
            m["spochybnenia"] = int(m.get("spochybnenia", 0)) + 1
            # Jedna negatívna spätná väzba nesmie automaticky vymazať poznatok
            nova_dov = max(0.05, stara_dov - 0.1)
            novy_stav = "spochybnene" if int(m.get("potvrdenia", 0)) == 0 else "konfliktny"
            if int(m.get("potvrdenia", 0)) > 0:
                konflikt = True
        else:
            nova_dov = stara_dov
            novy_stav = stary_stav

        historia.append({
            "cas": teraz_iso(),
            "typ": "spatna_vazba",
            "hodnotenie": h,
            "dovod": dovod or komentar,
            "stary_stav": stary_stav,
            "novy_stav": novy_stav,
            "stara_doveryhodnost": stara_dov,
            "nova_doveryhodnost": nova_dov,
            "spatna_vazba_id": fb_id,
        })

        m["stav_poznatku"] = novy_stav
        m["historia_zmien"] = historia
        m["spatne_vazby"] = spatne
        m["posledna_spatna_vazba"] = zaznam_fb
        m["posledny_dovod"] = dovod or komentar

        aktualizovany = self.pamat.dlhodoba.aktualizuj(aktualny.identifikator, metadata=m, doveryhodnost=nova_dov)
        if aktualizovany is None:
            return VysledokUcenia(False, "Spätná väzba nebola perzistovaná.", poznatok_id=aktualny.identifikator, spatna_vazba_id=fb_id, zamietnute=True, metadata={"perzistovane": False})
        return VysledokUcenia(
            True,
            "Spätná väzba spracovaná a poznatok aktualizovaný bez straty histórie.",
            poznatok_id=aktualny.identifikator,
            spatna_vazba_id=fb_id,
            konflikt=konflikt,
            metadata={"stary_stav": stary_stav, "novy_stav": novy_stav, "doveryhodnost": nova_dov, "perzistovane": True},
        )

    @property
    def navrhy(self) -> list[NavrhZlepsenia]:
        with self._lock:
            return list(self._navrhy)
