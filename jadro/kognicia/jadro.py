"""Kognitívne jadro ELA-AV0.1."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from jadro.spolocne.kontrakty import (
    InternaReprezentacia,
    KandidatInterpretacie,
    novy_id,
    teraz_iso,
)
from jadro.spolocne.udalosti import SberacUdalosti


@dataclass
class VysledokSpracovania:
    reprezentacia: InternaReprezentacia
    kandidati: list[KandidatInterpretacie]
    kontext: dict[str, Any] = field(default_factory=dict)
    neistota: float = 0.0
    poznamky: list[str] = field(default_factory=list)


class KognitivneJadro:
    """Prijíma normalizované vstupy, tvorí reprezentácie a interpretácie."""

    def __init__(self, udalosti: SberacUdalosti | None = None) -> None:
        self.udalosti = udalosti or SberacUdalosti()

    def normalizuj(self, typ_modalu: str, obsah: str, metadata: dict[str, Any] | None = None) -> InternaReprezentacia:
        metadata = dict(metadata or {})
        text = obsah if isinstance(obsah, str) else str(obsah)
        normalizovany = " ".join(text.strip().split())
        neistota = 0.0
        if typ_modalu in ("audio", "image"):
            neistota = 0.35 if normalizovany else 0.8
            if not normalizovany:
                normalizovany = f"[{typ_modalu}_vstup_bez_popisu]"
        elif not normalizovany:
            neistota = 1.0
        rep = InternaReprezentacia(
            identifikator=novy_id("rep"),
            typ_modalu=typ_modalu,
            obsah=text,
            normalizovany_obsah=normalizovany,
            metadata=metadata,
            neistota=neistota,
        )
        self.udalosti.zapis("kognicia.normalizacia", "kognitivne_jadro", reprezentacia_id=rep.identifikator, typ_modalu=typ_modalu)
        return rep

    def _relevantnost_skusenosti(self, skusenost: dict[str, Any], text: str) -> float:
        obsah = str(skusenost.get("obsah", "")).lower()
        slova = [s for s in "".join(ch.lower() if ch.isalnum() else " " for ch in text).split() if len(s) > 2]
        if not slova:
            return 0.0
        zhody = sum(1 for s in slova if s in obsah)
        return zhody / max(1, len(slova))

    def interpretuj(self, reprezentacia: InternaReprezentacia, kontext: dict[str, Any] | None = None) -> VysledokSpracovania:
        kontext = dict(kontext or {})
        text = reprezentacia.normalizovany_obsah
        kandidati: list[KandidatInterpretacie] = []
        poznamky: list[str] = []
        dolny = text.lower()

        # Kandidát 1: priama interpretácia obsahu
        kandidati.append(KandidatInterpretacie(
            identifikator=novy_id("int"),
            obsah=text,
            skore=0.7 if text else 0.0,
            dovod="priama_interpretacia",
            neistota=reprezentacia.neistota,
        ))

        # Kontextové prepojenie (pracovná pamäť)
        if kontext.get("posledne_temy"):
            kandidati.append(KandidatInterpretacie(
                identifikator=novy_id("int"),
                obsah=f"{text} (kontext: {kontext['posledne_temy']})",
                skore=0.55,
                dovod="kontextova_interpretacia",
                neistota=min(1.0, reprezentacia.neistota + 0.1),
            ))

        # Využitie dlhodobých skúseností (kontinuita medzi reláciami)
        skusenosti = list(kontext.get("relevantne_skusenosti") or [])
        pouzite_skusenosti = []
        for sk in skusenosti:
            rel = self._relevantnost_skusenosti(sk, dolny)
            stav = str(sk.get("stav_poznatku", "neznamy"))
            # Ignoruj irelevantné; pri nízkej zhode neovplyvňuj
            if rel <= 0.0:
                continue
            # Rozlíšenie potvrdených poznatkov od hypotéz/konfliktov
            if stav == "spochybnene":
                vah = 0.35
            elif stav == "konfliktny":
                vah = 0.45
            elif stav == "potvrdene":
                vah = 0.75
            else:
                vah = 0.55
            skore = min(0.9, 0.45 + rel * 0.25 + vah * 0.2)
            kandidati.append(KandidatInterpretacie(
                identifikator=novy_id("int"),
                obsah=f"{text} | skúsenosť: {sk.get('obsah','')}",
                skore=skore,
                dovod=f"skusenost:{stav}:{sk.get('id','')}",
                neistota=max(0.05, 1.0 - float(sk.get("doveryhodnost", 0.5))),
            ))
            pouzite_skusenosti.append({
                "id": sk.get("id"),
                "stav_poznatku": stav,
                "doveryhodnost": sk.get("doveryhodnost"),
                "povod": sk.get("povod"),
                "dovod_pouzitia": "zhoda_kontextu_a_relevantnost",
                "relevantnost": round(rel, 3),
            })
            if len(pouzite_skusenosti) >= 3:
                break

        if skusenosti and not pouzite_skusenosti:
            poznamky.append("Načítané skúsenosti neboli dostatočne relevantné; rozhodnutie zostáva bez ich priameho vplyvu.")

        # Multimodálne poznámky
        if reprezentacia.typ_modalu == "audio":
            poznamky.append("Audio vstup: interpretácia závisí od kvality rozpoznania.")
        elif reprezentacia.typ_modalu == "image":
            poznamky.append("Obrazový vstup: interpretácia závisí od vizuálnej analýzy.")

        # Detekcia nedostatku informácií
        if len(text.split()) <= 1 and reprezentacia.typ_modalu == "text":
            poznamky.append("Vstup je veľmi stručný; možný nedostatok informácií.")

        # Vyhodnotenie neistoty
        neistota = reprezentacia.neistota
        if poznamky:
            neistota = min(1.0, neistota + 0.05 * len(poznamky))
        if pouzite_skusenosti:
            # relevantné potvrdené skúsenosti mierne znižujú neistotu, spochybnené zvyšujú opatrnosť
            stavy = [s.get("stav_poznatku") for s in pouzite_skusenosti]
            if any(s == "potvrdene" for s in stavy):
                neistota = max(0.0, neistota - 0.05)
            if any(s in ("spochybnene", "konfliktny") for s in stavy):
                neistota = min(1.0, neistota + 0.05)

        # Vyber najlepší kandidát ako primárny kontext
        najlepsi = max(kandidati, key=lambda k: k.skore) if kandidati else None
        spracovany_kontext = {
            **kontext,
            "primarna_interpretacia": najlepsi.obsah if najlepsi else text,
            "typ_modalu": reprezentacia.typ_modalu,
            "pocet_kandidatov": len(kandidati),
            "pouzite_skusenosti": pouzite_skusenosti,
            "pocet_nacitanych_skusenosti": len(skusenosti),
        }

        self.udalosti.zapis(
            "kognicia.interpretacia",
            "kognitivne_jadro",
            reprezentacia_id=reprezentacia.identifikator,
            kandidatov=len(kandidati),
            neistota=neistota,
        )
        return VysledokSpracovania(
            reprezentacia=reprezentacia,
            kandidati=kandidati,
            kontext=spracovany_kontext,
            neistota=neistota,
            poznamky=poznamky,
        )

    def spracuj(self, typ_modalu: str, obsah: str, metadata: dict[str, Any] | None = None, kontext: dict[str, Any] | None = None) -> VysledokSpracovania:
        rep = self.normalizuj(typ_modalu, obsah, metadata)
        return self.interpretuj(rep, kontext)
