"""Rozhodovací mechanizmus."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from jadro.planovanie.model_planu import Krok, Plan, validuj_plan
from jadro.spolocne.kontrakty import NavrhAkcie, novy_id
from jadro.spolocne.udalosti import SberacUdalosti
from bezpecnost.ochrana_akcii.politika_akcii import rozhodni_o_akcii


@dataclass
class RozhodnutiePlanu:
    plan: Plan
    validny: bool
    navrhy_akcii: list[NavrhAkcie]
    chyby: list[str] = field(default_factory=list)
    poznamky: list[str] = field(default_factory=list)


class RozhodovaciMechanizmus:
    def __init__(self, udalosti: SberacUdalosti | None = None) -> None:
        self.udalosti = udalosti or SberacUdalosti()

    def vytvor_plan(self, ciel: str, reprezentacia_obsah: str, kontext: dict[str, Any] | None = None) -> RozhodnutiePlanu:
        kontext = dict(kontext or {})
        poznamky: list[str] = []
        kroky = (
            Krok("k1_prijem", "Prijať a normalizovať vstup"),
            Krok("k2_interpretacia", "Interpretovať vstup a vytvoriť reprezentáciu", ("k1_prijem",)),
            Krok("k3_kontext", "Načítať kontext a pracovnú pamäť", ("k2_interpretacia",)),
            Krok("k4_plan", "Vytvoriť a validovať plán", ("k3_kontext",)),
            Krok("k5_rozhodnutie", "Vyhodnotiť rozhodnutie", ("k4_plan",)),
            Krok("k6_bezpecnost", "Preveriť bezpečnostnú politiku", ("k5_rozhodnutie",)),
            Krok("k7_vykonanie", "Vykonať bezpečnú akciu (dry-run/simulácia)", ("k6_bezpecnost",)),
            Krok("k8_vyhodnotenie", "Vyhodnotiť výsledok", ("k7_vykonanie",)),
            Krok("k9_pamat", "Uložiť informácie do pamäte", ("k8_vyhodnotenie",)),
            Krok("k10_odpoved", "Vrátiť výsledok", ("k9_pamat",)),
        )
        plan = Plan(ciel=ciel or "Spracovať požiadavku", kroky=kroky)
        validacia = validuj_plan(plan)
        navrhy: list[NavrhAkcie] = []

        # Kognitívne signály z orchestrátora - musia mať reálny vplyv na rozhodnutie
        neistota = float(kontext.get("metakognitivna_neistota", 0.0) or 0.0)
        istota = float(kontext.get("metakognitivna_istota", max(0.0, 1.0 - neistota)) or 0.0)
        potrebuje_vstup = bool(kontext.get("metakognitivna_potrebuje_vstup", False))
        rozpory = list(kontext.get("metakognitivne_rozpory") or [])
        pozornost_vybrane = list(kontext.get("pozornost_vybrane") or [])
        hypotezy = list(kontext.get("hypotezy") or [])
        temporal_spatial = dict(kontext.get("temporal_spatial") or {})
        opakovanie = kontext.get("opakovane_spracovanie") or {}
        pouzite_skusenosti = list(kontext.get("pouzite_skusenosti") or kontext.get("relevantne_skusenosti") or [])

        riziko = "nizke"
        vyzaduje_schvalenie = False
        rezim_odpovede = "normalny"
        dovod = "Bezpečná odpoveď v režime čítania"

        if pouzite_skusenosti:
            ids = [str(s.get("id")) for s in pouzite_skusenosti if s.get("id")]
            stavy = [str(s.get("stav_poznatku", "neznamy")) for s in pouzite_skusenosti]
            poznamky.append(f"Zohľadnené skúsenosti: {', '.join(ids[:3])} (stavy: {', '.join(stavy[:3])}).")
        if kontext.get("pocet_relevantnych_skusenosti") and not pouzite_skusenosti:
            poznamky.append("Načítané skúsenosti neboli použité pre nízku relevanciu.")
        if pozornost_vybrane:
            poznamky.append(f"Pozornosť vybrala {len(pozornost_vybrane)} signálov.")
        if hypotezy:
            top = hypotezy[0]
            poznamky.append(f"Top hypotéza: {top.get('id', '?')} skore={top.get('skore', 0)}.")
        if temporal_spatial:
            poznamky.append("Temporal/spatial kontext zohľadnený.")
        if opakovanie:
            poznamky.append(f"Opakované spracovanie: iteracie={opakovanie.get('iteracie')}, neistota={opakovanie.get('neistota')}.")

        if potrebuje_vstup or neistota >= 0.75:
            rezim_odpovede = "ziadat_doplnenie"
            riziko = "stredne"
            dovod = "Vysoká neistota alebo nedostatok informácií; bezpečná odpoveď vyžaduje doplnenie"
            poznamky.append("Metakognícia signalizuje vysokú neistotu/potrebu doplnenia.")
        elif rozpory or neistota >= 0.45:
            rezim_odpovede = "opatrny"
            riziko = "stredne"
            dovod = "Rozpory alebo zvýšená neistota; odpoveď bude opatrná a overovacia"
            if rozpory:
                poznamky.append(f"Zohľadnené rozpory: {len(rozpory)}.")

        # Skúsenosti s konfliktom/spochybnením zvyšujú opatrnosť
        stavy_skusenosti = [str(s.get("stav_poznatku", "")).lower() for s in pouzite_skusenosti]
        if any(s in ("spochybnene", "konfliktny") for s in stavy_skusenosti) and rezim_odpovede == "normalny":
            rezim_odpovede = "opatrny"
            riziko = "stredne"
            dovod = "Relevantné skúsenosti sú spochybnené/konfliktné; odpoveď bude opatrná"
            poznamky.append("Skúsenosti obsahujú spochybnené/konfliktné poznatky.")

        parametre_akcie = {
            "obsah": reprezentacia_obsah,
            "kontext_kroky": len(plan.kroky),
            "pouzite_skusenosti_ids": [s.get("id") for s in pouzite_skusenosti if s.get("id")],
            "rezim_odpovede": rezim_odpovede,
            "metakognitivna_istota": istota,
            "metakognitivna_neistota": neistota,
            "metakognitivne_rozpory": rozpory[:5],
            "pozornost_vybrane": pozornost_vybrane[:5],
            "hypotezy": hypotezy[:3],
            "temporal_spatial": temporal_spatial,
            "opakovane_spracovanie": opakovanie if isinstance(opakovanie, dict) else {},
        }
        navrhy.append(NavrhAkcie(
            identifikator=novy_id("akcia"),
            typ_akcie="citanie",
            parametre=parametre_akcie,
            dovod=dovod,
            vyzaduje_schvalenie=vyzaduje_schvalenie,
            riziko=riziko,
        ))

        # Ak kontext žiada zápis (len ako návrh – policy ho odmietne v read-only)
        if kontext.get("navrhni_zapis"):
            zapis_riziko = "vysoke" if rezim_odpovede in ("ziadat_doplnenie", "opatrny") else "stredne"
            navrhy.append(NavrhAkcie(
                identifikator=novy_id("akcia"),
                typ_akcie="zapis",
                parametre={"co": kontext.get("navrhni_zapis"), "rezim_odpovede": rezim_odpovede, "metakognitivna_neistota": neistota},
                dovod="Navrhnutý zápis – vyžaduje kontrolu" + ("; zvýšené riziko pri neistote/rozporoch" if zapis_riziko == "vysoke" else ""),
                vyzaduje_schvalenie=True,
                riziko=zapis_riziko,
            ))

        self.udalosti.zapis("rozhodovanie.plan", "rozhodovaci_mechanizmus", validny=validacia.platny, akcii=len(navrhy), rezim_odpovede=rezim_odpovede)
        return RozhodnutiePlanu(
            plan=plan,
            validny=validacia.platny,
            navrhy_akcii=navrhy,
            chyby=list(validacia.chyby),
            poznamky=poznamky,
        )
