"""Hlavný riadiaci tok ELA-AV0.1 – spája všetky vrstvy."""
from __future__ import annotations

import time
import traceback
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from jadro.spolocne.kontrakty import novy_id, teraz_iso, NavrhAkcie, VysledokKroku, VysledokSystemu, StavPoziadavky
from jadro.spolocne.udalosti import SberacUdalosti
from jadro.spolocne.config import nacitaj_konfiguraciu, KonfiguraciaSystemu
from jadro.kognicia.jadro import KognitivneJadro
from jadro.kauzalne.kauzalne import KauzálnyModul
from jadro.metakognicia.vrstva import MetakognitivnaVrstva
from jadro.rozhodovanie.rozhodovac import RozhodovaciMechanizmus
from pamat.sprava.spravca import SpravcaPamate
from pamat.rozhranie.modely import TypPamate
from bezpecnost.runtime.kontrola import BezpecnostnyRuntime
from behove_prostredie.executor.executor import Executor, StavAkcie
from behove_prostredie.zivotny_cyklus.spravca import SpravcaZivotnehoCyklu
from pozorovatelnost.zaznamy.logger import StrukturovanyLogger
from pozorovatelnost.metryky.metriky import ZberacMetrik
from pozorovatelnost.diagnostika.diagnostika import Diagnostika
from ucenie.vyhodnotenie.vyhodnotenie import Vyhodnotovac
from ucenie.spatna_vazba.zber import ZberSpatnejVazby
from ucenie.sprava_poznatkov.spravca import SpravcaPoznatkov
from jadro.temporal.temporal_uvahovanie import TemporalnyReasoning, TemporalnyModel
from jadro.spatial.spatialni_uvahovanie import SpatialnyUvahovanie, PriestorovýModel


@dataclass
class KontextBehu:
    identifikator_pozadavky: str
    identifikator_relacie: str
    korelacny_identifikator: str


class SystemELA:
    def __init__(self, koren: Path | None = None, testovaci_rezim: bool = False) -> None:
        self.koren = Path(koren) if koren else Path(__file__).resolve().parents[1]
        self.testovaci_rezim = testovaci_rezim
        self.udalosti = SberacUdalosti()
        self.logger = StrukturovanyLogger()
        self.metriky = ZberacMetrik()
        self.diagnostika = Diagnostika(self.logger, self.metriky, self.udalosti)
        self.konfiguracia = nacitaj_konfiguraciu(self.koren)
        self.zivotny_cyklus = SpravcaZivotnehoCyklu(self.udalosti)

        self.kognicia = KognitivneJadro(self.udalosti)
        self.kauzalny_modul = KauzálnyModul(udalosti=self.udalosti)
        self.metakognicia = MetakognitivnaVrstva(self.udalosti)
        self.pamat = SpravcaPamate(self.koren, self.udalosti, testovaci_rezim=testovaci_rezim)
        self.rozhodovac = RozhodovaciMechanizmus(self.udalosti)
        self.bezpecnost = BezpecnostnyRuntime(self.konfiguracia, self.udalosti)
        self.executor = Executor(self.bezpecnost, self.udalosti)
        self.vyhodnotovac = Vyhodnotovac()
        self.spatna_vazba = ZberSpatnejVazby()
        self.poznatky = SpravcaPoznatkov(self.pamat)

        # Temporal a spatial vrstvy
        self.temporalny_uvahovanie = TemporalnyReasoning()
        self.temporalny_model = TemporalnyModel()
        self.spatialny_uvahovanie = SpatialnyUvahovanie()
        self.priestorovy_model = PriestorovýModel()

        for komp in ["kognicia", "metakognicia", "pamat", "rozhodovanie", "bezpecnost", "executor", "pozorovatelnost", "ucenie", "api"]:
            self.zivotny_cyklus.registruj(komp)
        self.udalosti.zapis("system.inicializacia", "orchestrator", testovaci_rezim=testovaci_rezim)

    def spracuj_pozadavku(self, obsah: str, identifikator_relacie: str = "lokalna", typ_vstupu: str = "text", metadata: dict[str, Any] | None = None, schvalene: bool = False, navrhni_zapis: bool = False) -> VysledokSystemu:
        metadata = dict(metadata or {})
        korelacny = novy_id("corr")
        poziadavka_id = novy_id("req")
        kroky: list[VysledokKroku] = []
        t0 = time.monotonic()

        def pridaj_krok(nazov: str, uspesny: bool, vystup: Any = None, chyba: str | None = None) -> None:
            kroky.append(VysledokKroku(nazov_kroku=nazov, uspesny=uspesny, vystup=vystup, chyba=chyba))

        try:
            # 1. Príjem
            self.logger.info("Príjem požiadavky", "orchestrator", korelacny, poziadavka_id=poziadavka_id)
            pridaj_krok("prijem", True, {"poziadavka_id": poziadavka_id, "typ": typ_vstupu})

            # 2. Vnímanie/kognícia (vrátane načítania relevantných dlhodobých skúseností)
            with self.metriky.casovac("kognicia_ms"):
                kontext_pamat = self.pamat.kontext_pre_spracovanie(obsah)
                kog = self.kognicia.spracuj(typ_vstupu, obsah, metadata, kontext_pamat)
            self.pamat.zaznamenaj_pracovne(kog.reprezentacia.normalizovany_obsah, {"krok": "kognicia"}, korelacny)
            pouzite_skusenosti = list(kog.kontext.get("pouzite_skusenosti") or [])
            pridaj_krok("kognicia", True, {
                "reprezentacia_id": kog.reprezentacia.identifikator,
                "kandidatov": len(kog.kandidati),
                "neistota": kog.neistota,
                "nacitane_skusenosti": kontext_pamat.get("pocet_relevantnych_skusenosti", 0),
                "pouzite_skusenosti": pouzite_skusenosti,
            })

            # 3. Metakognícia
            with self.metriky.casovac("metakognicia_ms"):
                meta = self.metakognicia.vyhodnot(kog, kontext_pamat)
            
            # Zaznamovať metakognitívne hodnotenie do kroku
            pridaj_krok("metakognicia", True, {"istota": meta.istota, "neistota": meta.neistota, "potrebuje_vstup": meta.potrebuje_vstup, "rozpory": meta.rozpory})
            
            # METAKOGNITIVNÁ REGULÁCIA: Použiť metakognitivne výsledky na spracovanie
            meta_kontext = {
                "istota": meta.istota,
                "neistota": meta.neistota,
                "potrebuje_vstup": meta.potrebuje_vstup,
                "rozpory": list(meta.rozpory) if meta.rozpory else [],
                "odporucania": list(meta.odporucania) if hasattr(meta, 'odporucania') and meta.odporucania else [],
            }
            
            # Ak je vysoká neistota, pokúsiť sa oAlternatívnu interpretáciu
            if meta.neistota > 0.7 and len(kog.kandidati) > 1:
                # Skúsiť najlepší kandidát s najvyšším skórom, ak existuje
                if kog.kandidati:
                    najlepsi_kandidat = max(kog.kandidati, key=lambda k: k.skore)
                    prim = kog.kontext.get("primarna_interpretacia", kog.reprezentacia.normalizovany_obsah)
            # Pridanie kauzalného kontextu do odpovede
            if self.kauzalny_modul is not None:
                kauzalna_príčina = self.kauzalny_modul.navrhn_príčinu(
                    efektný_uzol=kog.reprezentacia.normalizovany_obsah,
                    kandidáti=[k.obsah for k in kog.kandidati]
                )
                if kauzalna_príčina:
                    prim = f"{prim} | kauzalná príčina: {kauzalna_príčina}"
                    # Ak máme viacerých kandidátov a primárna interpretácia je nezávislá, použiť najlepší kandidát
                    if len(kog.kandidati) > 1 and kog.kandidati[0].skore < 0.5:
                        prim = kog.kandidati[0].obsah if kog.kandidati else prim
            
            # Ak je vysoká neistota a nemáme viacerých kandidátov, označiť potrebu ďalších informácií
            if meta.neistota > 0.7 and len(kog.kandidati) <= 1:
                meta.potrebuje_vstup = True
            
            # Pridať metakognitívne informácie do kontextu pre ďalšie kroky
            kontext_pamat["metakognitivna_vysledok"] = {
                "istota": meta.istota,
                "neistota": meta.neistota,
                "potrebuje_vstup": meta.potrebuje_vstup,
                "rozpory": list(meta.rozpory) if meta.rozpory else [],
                "odporucania": list(meta.odporucania) if hasattr(meta, 'odporucania') and meta.odporucania else [],
                "primarna_interpretacia_upravena": prim if 'prim' in locals() else kog.kontext.get("primarna_interpretacia", kog.reprezentacia.normalizovany_obsah)
            }

            # 4. Plánovanie
            ciel = f"Spracovať {typ_vstupu} požiadavku"
            plan_ctx = {"navrhni_zapis": navrhni_zapis} if navrhni_zapis else {}
            plan_ctx.update({
                "relevantne_skusenosti": kontext_pamat.get("relevantne_skusenosti", []),
                "pouzite_skusenosti": pouzite_skusenosti,
                "pocet_relevantnych_skusenosti": kontext_pamat.get("pocet_relevantnych_skusenosti", 0),
                "metakognitivna_istota": meta.istota,
                "metakognitivna_neistota": meta.neistota,
                "metakognitivne_rozpory": list(meta.rozpory) if meta.rozpory else [],
                "metakognitivna_potrebuje_vstup": meta.potrebuje_vstup,
            })
            rozhodnutie_plan = self.rozhodovac.vytvor_plan(ciel, kog.reprezentacia.normalizovany_obsah, plan_ctx)
            pridaj_krok("planovanie", rozhodnutie_plan.validny, {"kroky_planu": len(rozhodnutie_plan.plan.kroky), "navrhy": len(rozhodnutie_plan.navrhy_akcii), "poznamky": rozhodnutie_plan.poznamky})

            # 5. Rozhodnutie a bezpečnosť + executor
            vykonana = False
            navrh = rozhodnutie_plan.navrhy_akcii[0] if rozhodnutie_plan.navrhy_akcii else NavrhAkcie(novy_id("akcia"), "citanie", {}, "Predvolená akcia")
            if navrhni_zapis and len(rozhodnutie_plan.navrhy_akcii) > 1:
                navrh = rozhodnutie_plan.navrhy_akcii[1]  # test negatívneho scenára

            # Bezpečnostná kontrola (explicitne pred vykonaním)
            kontrola = self.bezpecnost.skontroluj_akciu(navrh.typ_akcie, navrh.parametre, schvalene=schvalene)
            pridaj_krok("bezpecnost", kontrola.povolene, {"povolene": kontrola.povolene, "dovod": kontrola.dovod, "audit_id": kontrola.audit_id})

            if kontrola.povolene:
                vys_akcie = self.executor.vykonaj(navrh, schvalene=schvalene)
                vykonana = vys_akcie.stav == StavAkcie.USPESNA.value
                pridaj_krok("vykonanie", vykonana, {"stav": vys_akcie.stav, "sprava": vys_akcie.sprava, "vystup": vys_akcie.vystup})
            else:
                pridaj_krok("vykonanie", False, {"stav": "zamietnuta", "dovod": kontrola.dovod}, chyba=kontrola.dovod)

            # 6. Vyhodnotenie
            uspesne = sum(1 for k in kroky if k.uspesny)
            evaluacia = self.vyhodnotovac.vyhodnot(uspesne, len(kroky), neistota=meta.neistota, zamietnuta_akcia=not kontrola.povolene)
            pridaj_krok("vyhodnotenie", evaluacia.uspesnost, {"pomer": evaluacia.metriky.get("pomer_uspechu"), "eval_id": evaluacia.identifikator})
            self.metakognicia.zaznamenaj_vysledok(evaluacia.uspesnost, {"eval_id": evaluacia.identifikator})

            # 7. Uloženie do dlhodobej pamäte (skúsenosti + poznatok) s prepojením a pôvodom
            ep_meta = {
                "poziadavka_id": poziadavka_id,
                "relacia_id": identifikator_relacie,
                "uspesnost": evaluacia.uspesnost,
                "stav_poznatku": "zaznamenane",
                "pouzite_skusenosti": [s.get("id") for s in pouzite_skusenosti if s.get("id")],
                "typ_vstupu": typ_vstupu,
            }
            ep = self.pamat.uloz_dlhodobo(TypPamate.EPIZODICKA.value, f"Požiadavka: {obsah[:200]}", ep_meta, "orchestrator", 0.8, korelacny)
            sem_meta = {
                "poziadavka_id": poziadavka_id,
                "relacia_id": identifikator_relacie,
                "zdroj_epizody_id": ep.identifikator,
                "stav_poznatku": "hypoteza" if (meta.neistota > 0.5 or not evaluacia.uspesnost) else "potvrdene",
                "historia_zmien": [{"cas": teraz_iso(), "typ": "vytvorenie", "dovod": "spracovanie_pozadavky", "eval_id": evaluacia.identifikator}],
                "spatne_vazby": [],
            }
            sem = self.pamat.uloz_dlhodobo(TypPamate.SEMANTICKA.value, f"Interpretácia: {kog.kontext.get('primarna_interpretacia','')[:200]}", sem_meta, "kognicia", 0.7 if evaluacia.uspesnost else 0.55, korelacny)
            pridaj_krok("dlhodoba_pamat", True, {"ulozene": True, "epizoda_id": ep.identifikator, "poznatok_id": sem.identifikator})

            # 8. Odpoveď
            prim = kog.kontext.get("primarna_interpretacia", kog.reprezentacia.normalizovany_obsah)
            
            # Pridanie kauzalného kontextu do odpovede
            if self.kauzalny_modul is not None:
                kauzalna_príčina = self.kauzalny_modul.navrhn_príčinu(
                    efektný_uzol=kog.reprezentacia.normalizovany_obsah,
                    kandidáti=[k.obsah for k in kog.kandidati]
                )
                if kauzalna_príčina:
                    prim = f"{prim} | kauzalná príčina: {kauzalna_príčina}"
            
            if not kontrola.povolene:
                odpoved_text = f"Akcia bola zamietnutá: {kontrola.dovod}"
                stav = StavPoziadavky.ZAMIETNUTA.value
                uspesna = False
            else:
                odpoved_text = f"Spracované: {prim}"
                stav = StavPoziadavky.DOKONCENA.value
                uspesna = True

            self.metriky.zaznamenaj("spracovanie_ms", (time.monotonic() - t0) * 1000.0, "ms")
            self.logger.info("Požiadavka spracovaná", "orchestrator", korelacny, stav=stav)
            self.udalosti.zapis("system.dokoncene", "orchestrator", korelacny_identifikator=korelacny, stav=stav)

            return VysledokSystemu(
                identifikator_pozadavky=poziadavka_id,
                stav=stav,
                odpoved=odpoved_text,
                uspesna=uspesna,
                kroky=kroky,
                navrh_akcie=navrh,
                vykonana_akcia=vykonana,
                kod_chyby=None if kontrola.povolene else "AKCIA_ZAMIETNUTA",
                metadata={
                    "korelacny_identifikator": korelacny,
                    "evaluacia": evaluacia.metriky,
                    "evaluacia_id": evaluacia.identifikator,
                    "metakognicia": {"istota": meta.istota, "neistota": meta.neistota},
                    "epizoda_id": ep.identifikator,
                    "poznatok_id": sem.identifikator,
                    "pouzite_skusenosti": [s.get("id") for s in pouzite_skusenosti if s.get("id")],
                    "relacia_id": identifikator_relacie,
                },
            )
        except Exception as e:
            self.logger.chyba(f"Chyba spracovania: {e}", "orchestrator", korelacny)
            pridaj_krok("chyba", False, chyba=str(e))
            return VysledokSystemu(
                identifikator_pozadavky=poziadavka_id,
                stav=StavPoziadavky.CHYBA.value,
                odpoved=f"Chyba: {e}",
                uspesna=False,
                kroky=kroky,
                kod_chyby="CHYBA_SPRACOVANIA",
                metadata={"korelacny_identifikator": korelacny},
            )

    def pridaj_spatnu_vazbu(self, hodnotenie: str, komentar: str = "", ciel_id: str | None = None, kontext: str = "", dovod: str = "", metadata: dict[str, Any] | None = None) -> dict[str, Any]:
        """Prijme spätnú väzbu, vyhodnotí ju a prepojí s poznatkom/skúsenosťou (bez zmeny bezpečnosti)."""
        meta = dict(metadata or {})
        fb = self.spatna_vazba.pridaj(hodnotenie, komentar, ciel_id=ciel_id, dovod=dovod or komentar, **meta)
        eval_v = self.vyhodnotovac.vyhodnot_spatnu_vazbu(hodnotenie, komentar, ciel_obsah=kontext)
        vys = self.poznatky.aplikuj_spatnu_vazbu(
            hodnotenie=hodnotenie,
            komentar=komentar,
            ciel_id=ciel_id,
            kontext=kontext,
            dovod=dovod or komentar,
            metadata=meta,
        )
        # auditovateľná udalosť učenia
        self.udalosti.zapis(
            "ucenie.spatna_vazba",
            "orchestrator",
            spatna_vazba_id=fb.identifikator,
            hodnotenie=hodnotenie,
            ciel_id=vys.poznatok_id or ciel_id,
            uspesne=vys.uspesne,
            konflikt=vys.konflikt,
            zamietnute=vys.zamietnute,
        )
        return {
            "spatna_vazba": fb.ako_slovnik(),
            "evaluacia": {"id": eval_v.identifikator, "uspesnost": eval_v.uspesnost, "metriky": eval_v.metriky, "poznamky": eval_v.poznamky},
            "ucenie": {
                "uspesne": vys.uspesne,
                "sprava": vys.sprava,
                "poznatok_id": vys.poznatok_id,
                "spatna_vazba_id": vys.spatna_vazba_id,
                "konflikt": vys.konflikt,
                "zamietnute": vys.zamietnute,
                "metadata": vys.metadata,
            },
        }

    def ukonci(self) -> None:
        self.zivotny_cyklus.ukonci()
        self.udalosti.zapis("system.ukoncenie", "orchestrator")
