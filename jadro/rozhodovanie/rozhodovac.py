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

        # Zohľadnenie relevantných skúseností pri rozhodovaní (bez obchádzania bezpečnosti)
        pouzite_skusenosti = list(kontext.get("pouzite_skusenosti") or kontext.get("relevantne_skusenosti") or [])
        if pouzite_skusenosti:
            ids = [str(s.get("id")) for s in pouzite_skusenosti if s.get("id")]
            stavy = [str(s.get("stav_poznatku", "neznamy")) for s in pouzite_skusenosti]
            poznamky.append(f"Zohľadnené skúsenosti: {', '.join(ids[:3])} (stavy: {', '.join(stavy[:3])}).")
        if kontext.get("pocet_relevantnych_skusenosti") and not pouzite_skusenosti:
            poznamky.append("Načítané skúsenosti neboli použité pre nízku relevanciu.")

        # Navrhnutá akcia: bezpečné čítanie/odpoveď (predvolený režim)
        typ_akcie = "citanie"
        navrh = NavrhAkcie(
            identifikator=novy_id("akcia"),
            typ_akcie=typ_akcie,
            parametre={
                "obsah": reprezentacia_obsah,
                "kontext_kroky": len(plan.kroky),
                "pouzite_skusenosti_ids": [s.get("id") for s in pouzite_skusenosti if s.get("id")],
            },
            dovod="Bezpečná odpoveď v režime čítania",
            vyzaduje_schvalenie=False,
            riziko="nizke",
        )
        navrhy.append(navrh)

        # Ak kontext žiada zápis (len ako návrh – policy ho odmietne v read-only)
        if kontext.get("navrhni_zapis"):
            navrhy.append(NavrhAkcie(
                identifikator=novy_id("akcia"),
                typ_akcie="zapis",
                parametre={"co": kontext.get("navrhni_zapis")},
                dovod="Navrhnutý zápis – vyžaduje kontrolu",
                vyzaduje_schvalenie=True,
                riziko="stredne",
            ))

        self.udalosti.zapis("rozhodovanie.plan", "rozhodovaci_mechanizmus", validny=validacia.platny, akcii=len(navrhy))
        return RozhodnutiePlanu(
            plan=plan,
            validny=validacia.platny,
            navrhy_akcii=navrhy,
            chyby=list(validacia.chyby),
            poznamky=poznamky,
        )
