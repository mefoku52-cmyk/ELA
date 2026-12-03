"""Hlavný riadiaci tok ELA-AV0.1 – spája všetky vrstvy."""
from __future__ import annotations

import hashlib
import json
import threading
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
from behove_prostredie.executor.executor import Executor, StavAkcie, ma_platny_vysledok_citania
from behove_prostredie.zivotny_cyklus.spravca import SpravcaZivotnehoCyklu
from pozorovatelnost.zaznamy.logger import StrukturovanyLogger
from pozorovatelnost.metryky.metriky import ZberacMetrik
from pozorovatelnost.diagnostika.diagnostika import Diagnostika
from ucenie.vyhodnotenie.vyhodnotenie import Vyhodnotovac
from ucenie.spatna_vazba.zber import ZberSpatnejVazby
from ucenie.sprava_poznatkov.spravca import SpravcaPoznatkov
from jadro.temporal.temporal_uvahovanie import TemporalnyReasoning
from jadro.spatial.spatialni_uvahovanie import SpatialnyUvahovanie
from jadro.opakovane_spracovanie.slucka import OpakovaneSpracovanie
from jadro.model_seba.model_seba import ModelSeba
from jadro.hypoteza.hypotety import HypotetickyModul, CielovaFunkcia
from jadro.pozornost.pozornost import MechanizmusPozornosti, PolozkaPozornosti
from behove_prostredie.idempotency import IdempotencyCriticalError, IdempotencyJournal


@dataclass
class KontextBehu:
    identifikator_pozadavky: str
    identifikator_relacie: str
    korelacny_identifikator: str


class SystemELA:
    def __init__(self, koren: Path | None = None, testovaci_rezim: bool = False) -> None:
        self.koren = Path(koren) if koren else Path(__file__).resolve().parents[1]
        self.autonomna_fronta_cesta = self.koren / "ulozisko" / "data" / "autonomny" / "fronta.json"
        self.testovaci_rezim = testovaci_rezim
        self._lock = threading.RLock()
        self.udalosti = SberacUdalosti()
        self.logger = StrukturovanyLogger()
        self.metriky = ZberacMetrik()
        self.diagnostika = Diagnostika(self.logger, self.metriky, self.udalosti)
        self.konfiguracia = nacitaj_konfiguraciu(self.koren)
        self.zivotny_cyklus = SpravcaZivotnehoCyklu(self.udalosti)

        self.kognicia = KognitivneJadro(self.udalosti)
        self.kauzalny_modul = KauzálnyModul(udalosti=self.udalosti)
        self.metakognicia = MetakognitivnaVrstva(self.udalosti)
        if getattr(self.konfiguracia, "pamat_explicitna", False):
            _pam_optin = self.konfiguracia.pamat.dlhodoba_povolena
        else:
            _pam_optin = getattr(self.konfiguracia, "sukromie_dlhodoba_pamat_povolena", None)
            if testovaci_rezim:
                _pam_optin = True
        self.pamat_povolena = bool(_pam_optin if _pam_optin is not None else testovaci_rezim)
        self.pamat = SpravcaPamate(self.koren, self.udalosti, testovaci_rezim=testovaci_rezim, dlhodoba_povolena=self.pamat_povolena)
        if getattr(self.pamat, "dlhodoba_stav", "ok") != "ok":
            self.pamat_povolena = False
        self.rozhodovac = RozhodovaciMechanizmus(self.udalosti)
        self.bezpecnost = BezpecnostnyRuntime(self.konfiguracia, self.udalosti)
        self.executor = Executor(self.bezpecnost, self.udalosti)
        self.vyhodnotovac = Vyhodnotovac()
        self.spatna_vazba = ZberSpatnejVazby()
        self.poznatky = SpravcaPoznatkov(self.pamat)

        # Rozšírené kognitívne vrstvy
        self.temporalny_uvahovanie = TemporalnyReasoning(kauzálny_modul=self.kauzalny_modul)
        self.spatialny_uvahovanie = SpatialnyUvahovanie(kauzálny_modul=self.kauzalny_modul)
        self.opakovane_spracovanie = OpakovaneSpracovanie(max_iteracii=2, cielova_neistota=0.25, udalosti=self.udalosti)
        self.model_seba = ModelSeba(self.udalosti)
        self.hypotezy = HypotetickyModul(udalosti=self.udalosti)
        self.pozornost = MechanizmusPozornosti(kapacita=5, udalosti=self.udalosti)

        for komp in ["kognicia", "metakognicia", "pamat", "rozhodovanie", "bezpecnost", "executor", "pozorovatelnost", "ucenie", "api", "temporal", "spatial", "opakovane_spracovanie", "model_seba", "hypotezy", "pozornost"]:
            self.zivotny_cyklus.registruj(komp)
        self.udalosti.zapis("system.inicializacia", "orchestrator", testovaci_rezim=testovaci_rezim)

    def _nastav_stav_komponentu(self, nazov: str, stav: str, detail: str = "") -> None:
        try:
            self.zivotny_cyklus.aktualizuj(nazov, stav, detail)
        except Exception:
            pass

    def spracuj_pozadavku(self, obsah: str, identifikator_relacie: str = "lokalna", typ_vstupu: str = "text", metadata: dict[str, Any] | None = None, schvalene: bool = False, navrhni_zapis: bool = False) -> VysledokSystemu:
        with self._lock:
            meta = dict(metadata or {})
            raw_key = meta.get("idempotency_key") or meta.get("uloha_id")
            if raw_key is None or not str(raw_key).strip():
                return self._spracuj_pozadavku_internal(obsah, identifikator_relacie, typ_vstupu, meta, schvalene, navrhni_zapis)

            key = str(raw_key)
            store_name = "idempotency_test" if self.testovaci_rezim else "idempotency"
            journal = IdempotencyJournal(self.koren / "ulozisko" / "data" / store_name)
            owner = novy_id("idem")
            # The per-key OS lock spans lookup, all effects, and verified completion.
            # It serializes separate SystemELA instances/processes, not only this RLock.
            with journal.zamkni(key):
                record = journal.nacitaj(key)
                # Migrate results written by the previous memory-backed cache before
                # allowing a new execution for that key. The lookup is exact and scans
                # metadata, not a bounded text-search result set.
                if record is None and self.pamat_povolena and getattr(self.pamat, "dlhodoba_stav", "ok") == "ok":
                    try:
                        legacy = self.pamat.dlhodoba.vyhladaj_idempotentny_vysledok(key)
                    except Exception as exc:
                        raise IdempotencyCriticalError(
                            f"Legacy idempotency lookup zlyhal; spracovanie je zablokované: {exc}"
                        ) from exc
                    if legacy is not None:
                        legacy_result = dict(legacy.metadata or {}).get("vysledok")
                        if not isinstance(legacy_result, dict):
                            raise IdempotencyCriticalError("Legacy idempotency záznam nemá platný výsledok.")
                        journal.importuj_dokonceny(key, "legacy-cache", legacy_result)
                        record = journal.nacitaj(key)
                if record and record.get("state") == "completed":
                    cached = record.get("result")
                    if not isinstance(cached, dict):
                        raise IdempotencyCriticalError("Dokončený idempotency záznam nemá platný výsledok.")
                    return VysledokSystemu(
                        identifikator_pozadavky=str(cached.get("identifikator_pozadavky") or novy_id("req")),
                        stav=str(cached.get("stav") or StavPoziadavky.DOKONCENA.value),
                        odpoved=str(cached.get("odpoved") or ""),
                        uspesna=bool(cached.get("uspesna", False)),
                        kroky=[],
                        navrh_akcie=None,
                        vykonana_akcia=bool(cached.get("vykonana_akcia", False)),
                        kod_chyby=cached.get("kod_chyby"),
                        metadata={**dict(cached.get("metadata") or {}), "idempotentne_z_cache": True, "idempotency_key": key},
                    )
                if record:
                    raise IdempotencyCriticalError(
                        "Idempotency key zostal po predchádzajúcom prerušení v neurčitom stave; opakovanie je zablokované."
                    )

                journal.rezervuj(key, owner)
                try:
                    result = self._spracuj_pozadavku_internal(
                        obsah, identifikator_relacie, typ_vstupu, meta, schvalene, navrhni_zapis
                    )
                    journal.dokonc(key, owner, result.ako_slovnik())
                except IdempotencyCriticalError:
                    raise
                except Exception as exc:
                    raise IdempotencyCriticalError(
                        f"Kritická chyba idempotencie; výsledok sa nesmie bezpečne zopakovať: {exc}"
                    ) from exc
                return result

    def _spracuj_pozadavku_internal(self, obsah: str, identifikator_relacie: str = "lokalna", typ_vstupu: str = "text", metadata: dict[str, Any] | None = None, schvalene: bool = False, navrhni_zapis: bool = False) -> VysledokSystemu:
        metadata = dict(metadata or {})

        # 8b. Vlastná iniciatíva - rozhodnutie, či má systém vytvoriť ďalšiu internú úlohu
        # na základe vlastných pozorovaní, neúspešných cieľov a uložených poznatkov
        initi = self._zhodnot_iniciativu(metadata=metadata)
        if initi is not None:
            try:
                from behove_prostredie.autonomny_beh import TrvalaFrontaUloh

                fronta = TrvalaFrontaUloh(self.autonomna_fronta_cesta)
                zaznam = fronta.pridaj(
                    initi["obsah"],
                    uloha_id=initi["uloha_id"],
                    metadata={
                        **dict(initi.get("metadata") or {}),
                        "typ": "iniciativa",
                        "pvod": initi.get("pvod"),
                        "dovod": initi.get("dovod"),
                    },
                )
                initi["stav"] = zaznam.stav
                initi["fronta_zapisany"] = True
            except Exception as exc:
                # Enqueue is best-effort for the current request, but the failure
                # must be visible; never claim that an initiative reached the queue.
                initi["stav"] = "chyba_fronty"
                initi["fronta_zapisany"] = False
                initi["chyba_fronty"] = f"{type(exc).__name__}: {exc}"
            try:
                event_name = (
                    "autonomia.iniciativa.fronta_stav"
                    if initi["fronta_zapisany"]
                    else "autonomia.iniciativa.zapis_zlyhal"
                )
                self.udalosti.zapis(
                    event_name,
                    "orchestrator",
                    uloha_id=initi["uloha_id"],
                    stav=initi["stav"],
                    chyba=initi.get("chyba_fronty"),
                )
            except Exception:
                # Queue state is authoritative; observability must not alter it.
                pass
            # Inicializujeme metadáta iniciatívy, ak neexistujú
            if "vlastna_iniciativa" not in metadata:
                metadata["vlastna_iniciativa"] = {}
            # Pridáme informáciu o iniciatíve do metadata
            metadata["vlastna_iniciativa"]["uloha_id"] = initi["uloha_id"]
            metadata["vlastna_iniciativa"]["obsah"] = initi["obsah"]
            metadata["vlastna_iniciativa"]["stav"] = initi["stav"]
            metadata["vlastna_iniciativa"]["vlastnik"] = initi["vlastnik"]
            metadata["vlastna_iniciativa"]["pvod"] = initi["pvod"]
            metadata["vlastna_iniciativa"]["dovod"] = initi["dovod"]
            metadata["vlastna_iniciativa"]["vytvorene"] = initi["vytvorene"]
            metadata["vlastna_iniciativa"]["max_pokusov"] = initi.get("max_pokusov", 3)
            metadata["vlastna_iniciativa"]["metadata"] = initi.get("metadata", {})
            metadata["vlastna_iniciativa"]["fronta_zapisany"] = initi.get("fronta_zapisany", False)
            metadata["vlastna_iniciativa"]["chyba_fronty"] = initi.get("chyba_fronty")

        korelacny = novy_id("corr")
        poziadavka_id = novy_id("req")
        idempotency_key = metadata.get("idempotency_key") or metadata.get("uloha_id")
        kroky: list[VysledokKroku] = []
        t0 = time.monotonic()
        identifikator_relacie = str(identifikator_relacie or "lokalna").strip() or "lokalna"
        for komp in ["kognicia", "metakognicia", "pamat", "rozhodovanie", "bezpecnost", "executor", "pozorovatelnost", "ucenie", "temporal", "spatial", "opakovane_spracovanie", "model_seba", "hypotezy", "pozornost"]:
            self._nastav_stav_komponentu(komp, "bezi", "spracovanie_pozadavky")

        def pridaj_krok(nazov: str, uspesny: bool, vystup: Any = None, chyba: str | None = None, komponent: str | None = None) -> None:
            kroky.append(VysledokKroku(nazov_kroku=nazov, uspesny=uspesny, vystup=vystup, chyba=chyba))
            if komponent:
                self._nastav_stav_komponentu(komponent, "ok" if uspesny else "chyba", chyba or nazov)

        def zlyhanie_vstupu(kod: str, sprava: str) -> VysledokSystemu:
            pridaj_krok("validacia_vstupu", False, {"kod": kod}, chyba=sprava, komponent="pozorovatelnost")
            for komp in ["kognicia", "metakognicia", "pamat", "rozhodovanie", "bezpecnost", "executor", "ucenie", "temporal", "spatial", "opakovane_spracovanie", "model_seba", "hypotezy", "pozornost"]:
                self._nastav_stav_komponentu(komp, "preskocene", kod)
            self.model_seba.zaznamenaj_vysledok("spracovanie_pozadavky", False)
            self.metriky.zaznamenaj("spracovanie_ms", (time.monotonic() - t0) * 1000.0, "ms")
            return VysledokSystemu(
                identifikator_pozadavky=poziadavka_id,
                stav=StavPoziadavky.CHYBA.value,
                odpoved=sprava,
                uspesna=False,
                kroky=kroky,
                kod_chyby=kod,
                metadata={"korelacny_identifikator": korelacny, "relacia_id": identifikator_relacie, "validacia_vstupu": kod},
            )

        try:
            # 1. Príjem + validácia vstupu
            self.logger.info("Príjem požiadavky", "orchestrator", korelacny, poziadavka_id=poziadavka_id)
            if not isinstance(obsah, str):
                return zlyhanie_vstupu("NEPLATNY_VSTUP_TYP", "Vstup musí byť textový reťazec.")
            obsah_norm = obsah.strip()
            if not obsah_norm:
                return zlyhanie_vstupu("PRAZDNY_VSTUP", "Požiadavka je prázdna. Prosím doplňte konkrétny vstup.")
            if len(obsah_norm) > 8000:
                return zlyhanie_vstupu("VSTUP_PRILIS_DLHY", "Požiadavka je príliš dlhá; skráťte vstup na maximálne 8000 znakov.")
            povolene_typy = {"text", "audio", "image", "strukturovane"}
            if typ_vstupu not in povolene_typy:
                return zlyhanie_vstupu("NEPLATNY_TYP_VSTUPU", f"Nepodporovaný typ vstupu: {typ_vstupu}")
            obsah = obsah_norm
            pridaj_krok("prijem", True, {"poziadavka_id": poziadavka_id, "typ": typ_vstupu, "relacia_id": identifikator_relacie}, komponent="pozorovatelnost")

            # 2. Vnímanie/kognícia (vrátane načítania relevantných dlhodobých skúseností)
            with self.metriky.casovac("kognicia_ms"):
                kontext_pamat = self.pamat.kontext_pre_spracovanie(obsah, relacia_id=identifikator_relacie)
                kog = self.kognicia.spracuj(typ_vstupu, obsah, metadata, kontext_pamat)
            self.pamat.zaznamenaj_pracovne(kog.reprezentacia.normalizovany_obsah, {"krok": "kognicia", "relacia_id": identifikator_relacie}, korelacny, relacia_id=identifikator_relacie)
            pouzite_skusenosti = list(kog.kontext.get("pouzite_skusenosti") or [])
            pridaj_krok("kognicia", True, {
                "reprezentacia_id": kog.reprezentacia.identifikator,
                "kandidatov": len(kog.kandidati),
                "neistota": kog.neistota,
                "nacitane_skusenosti": kontext_pamat.get("pocet_relevantnych_skusenosti", 0),
                "pouzite_skusenosti": pouzite_skusenosti,
            }, komponent="kognicia")

            # 2b. Pozornosť - výber relevantných signálov
            polozky_pozornosti = []
            for i, k in enumerate(kog.kandidati):
                polozky_pozornosti.append(PolozkaPozornosti(
                    identifikator=k.identifikator or f"int-{i}",
                    obsah=k.obsah,
                    priorita=max(0.0, min(1.0, float(k.skore))),
                    zdroj="kognicia",
                    neistota=max(0.0, min(1.0, float(k.neistota))),
                ))
            for s in kontext_pamat.get("relevantne_skusenosti", [])[:3]:
                polozky_pozornosti.append(PolozkaPozornosti(
                    identifikator=str(s.get("id", novy_id("mem"))),
                    obsah=str(s.get("obsah", ""))[:200],
                    priorita=0.6 if s.get("stav_poznatku") == "potvrdene" else 0.4,
                    zdroj="pamat",
                    neistota=1.0 - float(s.get("doveryhodnost", 0.5)),
                ))
            vyber_pozornosti = self.pozornost.vyber(polozky_pozornosti, CielovaFunkcia(funkcia="spracovanie", parametre={"typ": typ_vstupu}))
            pridaj_krok("pozornost", True, {
                "vybrane": len(vyber_pozornosti.vybrane),
                "odlozene": len(vyber_pozornosti.odlozene),
                "skore_sucet": vyber_pozornosti.skore_sucet,
            }, komponent="pozornost")

            # 2c. Hypotézy
            vybrane_hyp, odlozene_hyp = self.hypotezy.generuj_hypotézy(kog, CielovaFunkcia(funkcia="interpretacia"))
            pridaj_krok("hypotezy", True, {
                "vybrane": len(vybrane_hyp),
                "odlozene": len(odlozene_hyp),
                "najlepsie_skore": vybrane_hyp[0].skore if vybrane_hyp else 0.0,
            }, komponent="hypotezy")

            # 3. Metakognícia
            with self.metriky.casovac("metakognicia_ms"):
                meta = self.metakognicia.vyhodnot(kog, kontext_pamat)

            prim = kog.kontext.get("primarna_interpretacia", kog.reprezentacia.normalizovany_obsah)
            vybrany_kandidat = max(kog.kandidati, key=lambda k: k.skore) if kog.kandidati else None
            # Pozornosť/hypotézy majú reálny vplyv na výber interpretácie
            if vyber_pozornosti.vybrane:
                top_poz = vyber_pozornosti.vybrane[0]
                for k in kog.kandidati:
                    if k.obsah == top_poz.obsah or k.identifikator == top_poz.identifikator:
                        vybrany_kandidat = k
                        break
            if vybrane_hyp:
                hyp_obsah = str(vybrane_hyp[0].obsah or "")
                for k in kog.kandidati:
                    if k.obsah and k.obsah in hyp_obsah:
                        vybrany_kandidat = k
                        break
            if vybrany_kandidat is not None:
                prim = vybrany_kandidat.obsah or prim
            if meta.neistota > 0.7 and len(kog.kandidati) <= 1:
                meta.potrebuje_vstup = True
            if meta.rozpory:
                meta.neistota = min(1.0, max(meta.neistota, 0.45))
                meta.istota = max(0.0, min(1.0, 1.0 - meta.neistota))

            pridaj_krok("metakognicia", True, {
                "istota": meta.istota,
                "neistota": meta.neistota,
                "potrebuje_vstup": meta.potrebuje_vstup,
                "rozpory": list(meta.rozpory),
                "vybrana_interpretacia": prim[:160],
            }, komponent="metakognicia")

            kontext_pamat["metakognitivna_vysledok"] = {
                "istota": meta.istota,
                "neistota": meta.neistota,
                "potrebuje_vstup": meta.potrebuje_vstup,
                "rozpory": list(meta.rozpory),
                "odporucania": list(meta.odporucania),
                "primarna_interpretacia_upravena": prim,
            }

            # 3b. Temporalne a spatialne uvažovanie
            from datetime import datetime
            temporal_event = self.temporalny_uvahovanie.zaznam_udalosti(
                identifikátor=poziadavka_id,
                popis=kog.reprezentacia.normalizovany_obsah[:200],
                čas=datetime.now(),
                zdroj="orchestrator",
                istota=max(0.0, 1.0 - meta.neistota),
                typ="zaznamenaná",
            )
            spatial_obj = self.spatialny_uvahovanie.pridej_objekt(
                identifikátor=f"obj_{poziadavka_id}",
                popis=kog.reprezentacia.normalizovany_obsah[:120],
                typ="abstraktny",
                pozícia=(meta.neistota, meta.istota, float(len(kog.kandidati))),
            )
            pridaj_krok("temporal_spatial", True, {
                "temporal_id": temporal_event.identifikátor,
                "spatial_id": spatial_obj.identifikátor,
            }, komponent="temporal")
            self._nastav_stav_komponentu("spatial", "ok", spatial_obj.identifikátor)

            # 3c. Opakované spracovanie - skutočné re-vyhodnotenie s novými dôkazmi/kontextom
            opakovanie_vys = None
            potreba_opakovania = (
                meta.neistota >= 0.45
                or meta.potrebuje_vstup
                or bool(meta.rozpory)
                or (vybrane_hyp and vybrane_hyp[0].skore < 0.6)
            )
            if potreba_opakovania and len(kog.kandidati) > 0:
                def _krok_opakovania(stav, i):
                    iter_kontext = dict(kontext_pamat)
                    iter_kontext["iteracia_opakovania"] = i
                    iter_kontext["predchadzajuca_neistota"] = stav.get("neistota")
                    iter_kontext["predchadzajuce_rozpory"] = list(stav.get("rozpory") or [])
                    iter_kontext["predchadzajuci_vyber"] = stav.get("vybrany")
                    # nové dôkazy: doplnené skúsenosti podľa aktuálneho výberu/rozporov
                    dopln_dotaz = f"{obsah} {stav.get('vybrany','')}"[:400]
                    extra = self.pamat.vyhladaj_relevantne_skusenosti(dopln_dotaz, limit=5) if self.pamat_povolena else []
                    exist_ids = {s.get("id") for s in iter_kontext.get("relevantne_skusenosti", [])}
                    for z in extra:
                        if z.identifikator in exist_ids:
                            continue
                        iter_kontext.setdefault("relevantne_skusenosti", []).append({
                            "id": z.identifikator, "typ": z.typ, "obsah": z.obsah[:200],
                            "stav_poznatku": (z.metadata or {}).get("stav_poznatku", "neznamy"),
                            "doveryhodnost": z.doveryhodnost, "povod": z.povod, "cas_aktualizacie": z.cas_aktualizacie,
                        })
                        exist_ids.add(z.identifikator)

                    novy_kog = self.kognicia.spracuj(typ_vstupu, obsah, {**metadata, "iteracia_opakovania": i}, iter_kontext)
                    nova_meta = self.metakognicia.vyhodnot(novy_kog, iter_kontext)
                    nove_polozky = [PolozkaPozornosti(k.identifikator or f"int-{i}-{j}", k.obsah, max(0.0, min(1.0, float(k.skore))), "kognicia", max(0.0, min(1.0, float(k.neistota)))) for j, k in enumerate(novy_kog.kandidati)]
                    novy_vyber = self.pozornost.vyber(nove_polozky, CielovaFunkcia(funkcia="spracovanie_opakovanie", parametre={"iteracia": i}))
                    nove_hyp, _ = self.hypotezy.generuj_hypotézy(novy_kog, CielovaFunkcia(funkcia="interpretacia_opakovanie"))
                    vybrany = novy_kog.kontext.get("primarna_interpretacia", novy_kog.reprezentacia.normalizovany_obsah)
                    if novy_vyber.vybrane:
                        top_obsah = novy_vyber.vybrane[0].obsah
                        for k in novy_kog.kandidati:
                            if k.obsah == top_obsah:
                                vybrany = k.obsah
                                break
                    if nove_hyp:
                        hobs = str(nove_hyp[0].obsah or "")
                        for k in novy_kog.kandidati:
                            if k.obsah and k.obsah in hobs:
                                vybrany = k.obsah
                                break
                    # neistota vychádza z nového vyhodnotenia, nie z pevnej delty
                    nova_neistota = float(nova_meta.neistota)
                    if nova_meta.rozpory:
                        nova_neistota = min(1.0, max(nova_neistota, 0.45))
                    novy_stav = {
                        "kandidati": novy_kog.kandidati,
                        "vybrany": vybrany,
                        "neistota": nova_neistota,
                        "rozpory": list(nova_meta.rozpory),
                        "pouzite_skusenosti": list(novy_kog.kontext.get("pouzite_skusenosti") or []),
                        "hypotezy": [{"id": h.identifikator, "skore": h.skore} for h in nove_hyp[:3]],
                        "pozornost": [p.identifikator for p in novy_vyber.vybrane[:3]],
                        "meta": nova_meta,
                    }
                    return novy_stav, nova_neistota

                ciel_neistota = 0.55 if (meta.potrebuje_vstup or meta.rozpory) else 0.25
                opakovanie_vys = self.opakovane_spracovanie.spusti(
                    {"kandidati": kog.kandidati, "vybrany": prim, "neistota": meta.neistota, "rozpory": list(meta.rozpory), "pouzite_skusenosti": pouzite_skusenosti},
                    meta.neistota,
                    _krok_opakovania,
                    cielova_neistota=ciel_neistota,
                    max_iteracii=3,
                )
                if opakovanie_vys.iteracie > 0:
                    final_stav = opakovanie_vys.stav if isinstance(opakovanie_vys.stav, dict) else {}
                    prim = final_stav.get("vybrany", prim)
                    meta.neistota = float(opakovanie_vys.neistota)
                    meta.istota = max(0.0, min(1.0, 1.0 - meta.neistota))
                    if "rozpory" in final_stav:
                        meta.rozpory = list(final_stav.get("rozpory") or [])
                    if final_stav.get("pouzite_skusenosti"):
                        pouzite_skusenosti = list(final_stav.get("pouzite_skusenosti") or pouzite_skusenosti)
                    pridaj_krok("opakovane_spracovanie", True, {
                        "iteracie": opakovanie_vys.iteracie,
                        "dovod": opakovanie_vys.dovod_zastavenia,
                        "neistota": opakovanie_vys.neistota,
                        "pouzite_skusenosti": [s.get("id") for s in pouzite_skusenosti if s.get("id")],
                        "aktivovane_pre": {"neistota": float(kog.neistota) >= 0.45 or bool(meta.rozpory), "rozpory": bool(meta.rozpory), "potrebuje_vstup": meta.potrebuje_vstup},
                    }, komponent="opakovane_spracovanie")
                else:
                    opakovanie_vys = None
                    self._nastav_stav_komponentu("opakovane_spracovanie", "preskocene", "ciel_dosiahnuty")
            else:
                self._nastav_stav_komponentu("opakovane_spracovanie", "preskocene", "podmienky_nesplnene")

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
                "pozornost_vybrane": [p.identifikator for p in vyber_pozornosti.vybrane],
                "hypotezy": [{"id": h.identifikator, "skore": h.skore, "obsah": h.obsah[:120]} for h in vybrane_hyp[:3]],
                "temporal_spatial": {"temporal_id": temporal_event.identifikátor, "spatial_id": spatial_obj.identifikátor},
                "opakovane_spracovanie": ({"iteracie": opakovanie_vys.iteracie, "neistota": opakovanie_vys.neistota, "dovod": opakovanie_vys.dovod_zastavenia} if opakovanie_vys else None),
            })
            rozhodnutie_plan = self.rozhodovac.vytvor_plan(ciel, prim or kog.reprezentacia.normalizovany_obsah, plan_ctx)
            pridaj_krok("planovanie", rozhodnutie_plan.validny, {"kroky_planu": len(rozhodnutie_plan.plan.kroky), "navrhy": len(rozhodnutie_plan.navrhy_akcii), "poznamky": rozhodnutie_plan.poznamky, "rezim_odpovede": (rozhodnutie_plan.navrhy_akcii[0].parametre.get("rezim_odpovede") if rozhodnutie_plan.navrhy_akcii else None)}, komponent="rozhodovanie")

            # 5. Rozhodnutie a bezpečnosť + executor
            vykonana = False
            navrh = rozhodnutie_plan.navrhy_akcii[0] if rozhodnutie_plan.navrhy_akcii else NavrhAkcie(novy_id("akcia"), "citanie", {}, "Predvolená akcia")
            if navrhni_zapis and len(rozhodnutie_plan.navrhy_akcii) > 1:
                navrh = rozhodnutie_plan.navrhy_akcii[1]
            rezim_odpovede = str(navrh.parametre.get("rezim_odpovede", "normalny"))
            navrh = NavrhAkcie(
                identifikator=navrh.identifikator,
                typ_akcie=navrh.typ_akcie,
                parametre={
                    **dict(navrh.parametre),
                    "primarna_interpretacia": prim,
                    "pozornost_vybrane_ids": [p.identifikator for p in vyber_pozornosti.vybrane],
                    "hypoteza_top": (vybrane_hyp[0].identifikator if vybrane_hyp else None),
                    "metakognicia_istota": meta.istota,
                    "metakognicia_neistota": meta.neistota,
                    "rozpory": list(meta.rozpory),
                },
                dovod=navrh.dovod,
                vyzaduje_schvalenie=navrh.vyzaduje_schvalenie,
                riziko=navrh.riziko,
            )

            kontrola = self.bezpecnost.skontroluj_akciu(navrh.typ_akcie, navrh.parametre, schvalene=schvalene)
            pridaj_krok("bezpecnost", kontrola.povolene, {"povolene": kontrola.povolene, "dovod": kontrola.dovod, "audit_id": kontrola.audit_id}, komponent="bezpecnost")

            if kontrola.povolene:
                vys_akcie = self.executor.vykonaj(navrh, schvalene=schvalene)
                vykonana = vys_akcie.stav == StavAkcie.USPESNA.value
                vystup_akcie = vys_akcie.vystup
                if navrh.typ_akcie == "citanie" and not ma_platny_vysledok_citania(vystup_akcie):
                    vykonana = False
                pridaj_krok("vykonanie", vykonana, {"stav": vys_akcie.stav if vykonana else "chyba", "sprava": vys_akcie.sprava if vykonana else "Čítanie nemá overiteľný textový obsah a neprázdny zdroj.", "vystup": vystup_akcie}, chyba=None if vykonana else "VYKONANIE_NEUSPESNE", komponent="executor")
            else:
                pridaj_krok("vykonanie", False, {"stav": "zamietnuta", "dovod": kontrola.dovod}, chyba=kontrola.dovod, komponent="executor")

            # 6. Vyhodnotenie
            uspesne = sum(1 for k in kroky if k.uspesny)
            evaluacia = self.vyhodnotovac.vyhodnot(uspesne, len(kroky), neistota=meta.neistota, zamietnuta_akcia=not kontrola.povolene, vykonanie_uspesne=vykonana)
            # A failed/not-performed action is a failed outcome, regardless of the
            # fraction of upstream cognitive steps that completed.
            if not vykonana:
                evaluacia.uspesnost = False
                evaluacia.metriky["uspesnost_spracovania"] = False
                evaluacia.poznamky.append("Vykonanie nebolo úspešné; výsledok sa nepovažuje za úspech.")
            pridaj_krok("vyhodnotenie", evaluacia.uspesnost, {
                "pomer": evaluacia.metriky.get("pomer_uspechu"),
                "uspesnost_spracovania": evaluacia.uspesnost,
                "stav_ciela": evaluacia.stav_ciela,
                "zdroj_overenia_ciela": evaluacia.zdroj_overenia_ciela,
                "eval_id": evaluacia.identifikator,
            }, komponent="ucenie")
            self.metakognicia.zaznamenaj_vysledok(evaluacia.uspesnost, {
                "eval_id": evaluacia.identifikator,
                "uspesnost_spracovania": evaluacia.uspesnost,
                "stav_ciela": evaluacia.stav_ciela,
            })

            # 7. Uloženie do dlhodobej pamäte (skúsenosti + poznatok) s prepojením a pôvodom
            dlhodoba_stav = getattr(self.pamat, "dlhodoba_stav", "ok" if self.pamat_povolena else "vypnuta")
            if self.pamat_povolena and dlhodoba_stav == "ok" and vykonana and evaluacia.uspesnost:
                ep_meta = {
                    "poziadavka_id": poziadavka_id,
                    "relacia_id": identifikator_relacie,
                    "uspesnost": evaluacia.uspesnost,
                    "uspesnost_spracovania": evaluacia.uspesnost,
                    "stav_ciela": evaluacia.stav_ciela,
                    "stav_poznatku": "zaznamenane",
                    "pouzite_skusenosti": [s.get("id") for s in pouzite_skusenosti if s.get("id")],
                    "typ_vstupu": typ_vstupu,
                    "rezim_odpovede": rezim_odpovede,
                }
                ep = self.pamat.uloz_dlhodobo(TypPamate.EPIZODICKA.value, f"Požiadavka: {obsah[:200]}", ep_meta, "orchestrator", 0.8, korelacny)
                sem_meta = {
                    "poziadavka_id": poziadavka_id,
                    "relacia_id": identifikator_relacie,
                    "zdroj_epizody_id": ep.identifikator if ep else None,
                    "stav_poznatku": "hypoteza" if (meta.neistota > 0.5 or not evaluacia.uspesnost or evaluacia.stav_ciela == "neoverene") else "potvrdene",
                    "stav_ciela": evaluacia.stav_ciela,
                    "uspesnost_spracovania": evaluacia.uspesnost,
                    "historia_zmien": [{"cas": teraz_iso(), "typ": "vytvorenie", "dovod": "spracovanie_pozadavky", "eval_id": evaluacia.identifikator}],
                    "spatne_vazby": [],
                    "rozpory": list(meta.rozpory),
                }
                sem = self.pamat.uloz_dlhodobo(TypPamate.SEMANTICKA.value, f"Interpretácia: {prim[:200]}", sem_meta, "kognicia", 0.55 if evaluacia.stav_ciela == "neoverene" or not evaluacia.uspesnost else 0.7, korelacny)
                ulozene_ok = bool(ep and sem)
                if not ulozene_ok:
                    dlhodoba_stav = getattr(self.pamat, "dlhodoba_stav", "degradovana")
                    self.pamat_povolena = False
                pridaj_krok("dlhodoba_pamat", True, {"ulozene": ulozene_ok, "epizoda_id": ep.identifikator if ep else None, "poznatok_id": sem.identifikator if sem else None, "povolena": self.pamat_povolena, "stav": dlhodoba_stav, "chyba": getattr(self.pamat, "dlhodoba_chyba", None)}, komponent="pamat")
            else:
                ep = None
                sem = None
                self.pamat_povolena = False
                pridaj_krok("dlhodoba_pamat", True, {"ulozene": False, "povolena": False, "dovod": getattr(self.pamat, "dlhodoba_chyba", None) or "dlhodoba_pamat_vypnuta", "stav": dlhodoba_stav}, komponent="pamat")

            # 8. Odpoveď
            prim_text = prim
            if self.kauzalny_modul is not None:
                kauzalna_pricina = self.kauzalny_modul.navrhn_príčinu(
                    efektný_uzol=kog.reprezentacia.normalizovany_obsah,
                    kandidáti=[k.obsah for k in kog.kandidati],
                )
                if kauzalna_pricina:
                    prim_text = f"{prim_text} | kauzalná príčina: {kauzalna_pricina}"

            if not kontrola.povolene:
                odpoved_text = f"Akcia bola zamietnutá: {kontrola.dovod}"
                stav = StavPoziadavky.ZAMIETNUTA.value
                uspesna = False
            elif not vykonana:
                posledna = next((k for k in reversed(kroky) if k.nazov_kroku == "vykonanie"), None)
                dovod = (posledna.chyba if posledna else None) or (posledna.vystup.get("sprava") if posledna and isinstance(posledna.vystup, dict) else None) or "neuspesny_krok_vykonania"
                odpoved_text = f"Akcia nebola úspešne vykonaná: {dovod}"
                stav = StavPoziadavky.CHYBA.value
                uspesna = False
            else:
                if rezim_odpovede == "ziadat_doplnenie":
                    odpoved_text = f"Potrebujem doplnenie informácií: {prim_text}. Uveďte prosím viac detailov alebo upresnite cieľ."
                elif rezim_odpovede == "opatrny":
                    upoz = " Zistil som rozpory alebo neistotu; odpoveď je preto opatrná." if (meta.rozpory or meta.neistota >= 0.45) else ""
                    odpoved_text = f"Spracované opatrne: {prim_text}.{upoz}"
                else:
                    odpoved_text = f"Spracované: {prim_text}"
                stav = StavPoziadavky.DOKONCENA.value
                uspesna = True

            # Model seba eviduje finálny výsledok požiadavky, nie len pomer krokov.
            self.model_seba.zaznamenaj_vysledok("spracovanie_pozadavky", uspesna)
            self.model_seba.zaznamenaj_vysledok("bezpecnostna_kontrola", kontrola.povolene or not navrhni_zapis)

            self.metriky.zaznamenaj("spracovanie_ms", (time.monotonic() - t0) * 1000.0, "ms")
            self.logger.info("Požiadavka spracovaná", "orchestrator", korelacny, stav=stav)
            self.udalosti.zapis("system.dokoncene", "orchestrator", korelacny_identifikator=korelacny, stav=stav)
            for komp in ["kognicia", "metakognicia", "pamat", "rozhodovanie", "bezpecnost", "executor", "pozorovatelnost", "ucenie", "temporal", "spatial", "opakovane_spracovanie", "model_seba", "hypotezy", "pozornost"]:
                if self.zivotny_cyklus.komponenty.get(komp, None) and self.zivotny_cyklus.komponenty[komp].stav == "bezi":
                    self._nastav_stav_komponentu(komp, "ok", stav)

            dlhodoba_stav_final = getattr(self.pamat, "dlhodoba_stav", "ok" if self.pamat_povolena else "vypnuta")
            vysledok = VysledokSystemu(
                identifikator_pozadavky=poziadavka_id,
                stav=stav,
                odpoved=odpoved_text,
                uspesna=uspesna,
                kroky=kroky,
                navrh_akcie=navrh,
                vykonana_akcia=vykonana,
                kod_chyby=(None if uspesna else ("AKCIA_ZAMIETNUTA" if not kontrola.povolene else "VYKONANIE_NEUSPESNE")),
                metadata={
                    "korelacny_identifikator": korelacny,
                    "evaluacia": evaluacia.metriky,
                    "evaluacia_id": evaluacia.identifikator,
                    "vlastna_iniciativa": metadata.get("vlastna_iniciativa"),
                    "uspesnost_spracovania": evaluacia.uspesnost,
                    "stav_ciela": evaluacia.stav_ciela,
                    "zdroj_overenia_ciela": evaluacia.zdroj_overenia_ciela,
                    "metakognicia": {"istota": meta.istota, "neistota": meta.neistota, "rozpory": list(meta.rozpory), "potrebuje_vstup": meta.potrebuje_vstup},
                    "epizoda_id": ep.identifikator if ep else None,
                    "poznatok_id": sem.identifikator if sem else None,
                    "pouzite_skusenosti": [s.get("id") for s in pouzite_skusenosti if s.get("id")],
                    "relacia_id": identifikator_relacie,
                    "model_seba": {k: v.stav for k, v in self.model_seba.prehlad().items()},
                    "temporal_spatial": {"temporal_events": len(self.temporalny_uvahovanie.temporalny_model.udalosti), "spatial_objects": len(self.spatialny_uvahovanie.priestorový_model.objekty)},
                    "dlhodoba_pamat_povolena": self.pamat_povolena,
                    "dlhodoba_pamat_stav": dlhodoba_stav_final,
                    "dlhodoba_pamat_chyba": getattr(self.pamat, "dlhodoba_chyba", None),
                    "rezim_odpovede": rezim_odpovede,
                    "plan_poznamky": rozhodnutie_plan.poznamky,
                    "idempotency_key": idempotency_key,
                },
            )
            if idempotency_key and self.pamat_povolena and getattr(self.pamat, "dlhodoba_stav", "ok") == "ok":
                try:
                    # Compatibility mirror for existing diagnostics; the verified journal
                    # above is the safety-critical source of truth.
                    self.pamat.uloz_dlhodobo(
                        TypPamate.EPIZODICKA.value,
                        f"Idempotentny vysledok: {idempotency_key}",
                        {
                            "typ_zaznamu": "idempotentny_vysledok",
                            "idempotency_key": str(idempotency_key),
                            "vysledok": vysledok.ako_slovnik(),
                            "stav": vysledok.stav,
                            "uspesna": vysledok.uspesna,
                        },
                        "orchestrator",
                        1.0,
                        korelacny,
                    )
                except Exception:
                    pass

            # 8b. Jazyková vrstva AIChat (po úplnom spracovaní ELA)
            # AIChat recibiruje EXCLUSIVENE hotový výsledok ELA (odpoved_text)
            # AIChat nemá prístup k pôvodnému vstupu, kognícii, metakognícii,
            # pamäti, rozhodovaniu ani rozhodovacím mechanismom ELA.
            # AIChat môže len jazyčneformulovať výsledok ELA pre používateľa.
            ai_vystup_text = None
            try:
                # AIChat je voliteľný - gating podla oboch podmienok
                externy_cfg = self.konfiguracia.externy_model
                ai_povolené = bool(
                    externy_cfg
                    and externy_cfg.povoleny
                    and self.konfiguracia.bezpecnost.externe_modely
                )
                if not ai_povolené:
                    raise ValueError("AIChat je vypnutý v konfigurácii")
                from adaptery.aichat.adapter import AIChatAdapter
                from adaptery.model_externy.rozhranie import PoziadavkaNaModel
                ai_adapter = AIChatAdapter(
                    povolene=True,
                    base_url=str(getattr(externy_cfg, "base_url", "http://127.0.0.1:8000/v1")),
                    model=str(getattr(externy_cfg, "model", "default")),
                    timeout_s=float(getattr(externy_cfg, "timeout_s", 15.0)),
                    max_vystup_znakov=2000,
                )
                ai_poziadavka = PoziadavkaNaModel(
                    prompt=odpoved_text,
                    kontext={"typ_vstupu": "výsledok_ela"},
                    timeout_s=float(getattr(externy_cfg, "timeout_s", 15.0)),
                )
                ai_vysledok = ai_adapter.odosli(ai_poziadavka)
                if ai_vysledok.uspesna and ai_vysledok.obsah:
                    # AIChat úspešne formuloval výsledok
                    # Uložíme do metadata pre pozorovateľnosť
                    ai_vystup_text = ai_vysledok.obsah
                # Ak AIChat nevratí usable obsah, zostávame pri ELA výsledku
            except Exception:
                # Pri akéhokoľvek zlyhaní AIChat (zlyhanie, časový limit,
                # neplatná odpoveď, chýbajúci API kľúč) použijeme pôvodný ELA výsledok
                ai_vystup_text = None

            # AIChat výsledek sa používa iba na pozorovateľnosť a voliteľné zobrazenie
            # Ak AIChat vráti obsah, uložíme ho do metadata
            # Ak AIChat nevratí obsah alebo je vypnutý, metadata zostane None
            if ai_vystup_text is not None:
                vysledok.metadata["ai_vystup"] = ai_vystup_text
            # Ak AIChat nevrátil obsah, metadata neupresňujeme (ostáva bez tejto veličiny
            # alebo s predchádzajúcou hodnotou)

            return vysledok
        except Exception as e:
            self.logger.chyba(f"Chyba spracovania: {e}", "orchestrator", korelacny)
            pridaj_krok("chyba", False, chyba=str(e), komponent="pozorovatelnost")
            for komp in ["kognicia", "metakognicia", "pamat", "rozhodovanie", "bezpecnost", "executor", "ucenie", "temporal", "spatial", "opakovane_spracovanie", "model_seba", "hypotezy", "pozornost"]:
                if self.zivotny_cyklus.komponenty.get(komp, None) and self.zivotny_cyklus.komponenty[komp].stav == "bezi":
                    self._nastav_stav_komponentu(komp, "chyba", str(e))
            self.model_seba.zaznamenaj_vysledok("spracovanie_pozadavky", False)
            return VysledokSystemu(
                identifikator_pozadavky=poziadavka_id,
                stav=StavPoziadavky.CHYBA.value,
                odpoved=f"Chyba: {e}",
                uspesna=False,
                kroky=kroky,
                kod_chyby="CHYBA_SPRACOVANIA",
                metadata={"korelacny_identifikator": korelacny, "relacia_id": identifikator_relacie},
            )

    def pridaj_spatnu_vazbu(self, hodnotenie: str, komentar: str = "", ciel_id: str | None = None, kontext: str = "", dovod: str = "", metadata: dict[str, Any] | None = None) -> dict[str, Any]:
        """Prijme spätnú väzbu, vyhodnotí ju a prepojí s poznatkom/skúsenosťou (bez zmeny bezpečnosti)."""
        with self._lock:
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

    def _zhodnot_iniciativu(self, metadata: dict[str, Any] | None = None) -> dict[str, Any] | None:
        """Evaluate whether ELA should create a new internal initiative task.

        Podmienky na vytvorenie dalsieho internej ulohy:
        - Vysoka neistota (neistota > 0.7) po spracovaní
        - Detectované rozpory (rozpory) v interpretácii
        - Vyžadovanie ďalšieho vstupu (potrebuje_vstup)
        - Metakognitívne vytvorenie potrebuje_dalsie_spracovanie

        Vrátený slovník obsahuje údaje pre vytvorenie úlohy:
        - uloha_id, obsah, stav, původ, dôvod, cyklus ochrana proti duplicitám
        """
        with self._lock:
            metadata = dict(metadata or {})
            autonomna_metadata = metadata.get("autonomna_uloha_metadata")
            if isinstance(autonomna_metadata, dict) and autonomna_metadata.get("typ") == "iniciativa":
                return None
            # Získame aktuálny stav metakognície z historie
            meta_hist = getattr(self.metakognicia, "historia", []) or []
            last_eval = None
            for entry in reversed(meta_hist):
                if "neistota" in entry:
                    last_eval = entry
                    break

            neistota = last_eval.get("neistota", 0.5) if last_eval else 0.5
            rozpory = last_eval.get("rozpory", []) if last_eval else []
            potrebuje_vstup = last_eval.get("potrebuje_vstup", False) if last_eval else False
            potrebuje_dalsie_spracovanie = last_eval.get("potrebuje_dalsie_spracovanie", False) if last_eval else False

            vytvorit = False
            obsah = None
            dôvod = None

            # Podmínka 1: Vysoka neistota > 0.7
            if neistota > 0.7:
                vytvorit = True
                obsah = f"Iniciatíva: vyhliadanie riešenia pre vysokú neistotu ({neistota:.2f})"
                dôvod = "Vysoká neistota po spracovaní požiadavky - systém vyžaduje ďalšie uvažovanie"

            # Podmínka 2: Detectované rozpory
            if not vytvorit and rozpory:
                vytvorit = True
                obsah = f"Iniciatíva: vyhliadanie riešenia pre rozpory"
                dôvod = "Deteknuté rozpory v interpretácii - potrebné opätovné uvažovanie"

            # Podmínka 3: Vyžadovanie vstupu
            if not vytvorit and potrebuje_vstup:
                vytvorit = True
                obsah = f"Iniciatíva: žiadaný doplňujúci vstup"
                dôvod = "Systém vyžaduje dodatočné informácie na presnéššiu interpretáciu"

            # Podmienka 4: metakognícia výslovne odporúča ďalšie spracovanie.
            if not vytvorit and potrebuje_dalsie_spracovanie:
                vytvorit = True
                obsah = "Iniciatíva: opätovné uvažovanie na vyriešenie nejednoznačnosti"
                dôvod = "Metakognitívna vrstva odporúča ďalšie spracovanie"

            if not vytvorit:
                return None

            # Deduplikácia je viazaná na konkrétny metakognitívny signál.
            # Opakované spracovanie toho istého signálu tak nevytvorí novú úlohu.
            zdroj_meta_id = str(last_eval.get("id") or "") if last_eval else ""
            if not zdroj_meta_id:
                signal = {
                    "neistota": neistota,
                    "rozpory": rozpory,
                    "potrebuje_vstup": potrebuje_vstup,
                    "potrebuje_dalsie_spracovanie": potrebuje_dalsie_spracovanie,
                    "cas": last_eval.get("cas") if last_eval else None,
                }
                zdroj_meta_id = hashlib.sha256(
                    json.dumps(signal, ensure_ascii=False, sort_keys=True).encode("utf-8")
                ).hexdigest()
            seed = f"{zdroj_meta_id}|{dôvod}|{obsah}"
            uloha_id = f"iniciativa-{hashlib.sha256(seed.encode('utf-8')).hexdigest()[:24]}"
            teraz = teraz_iso()

            return {
                "uloha_id": uloha_id,
                "obsah": obsah,
                "stav": "caka",
                "vlastnik": "system",
                "pvod": "metakognitivna_vrstva",
                "dovod": dôvod,
                "vytvorene": teraz,
                "aktualizovane": teraz,
                "max_pokusov": 3,
                "metadata": {
                    "typ": "iniciativa",
                    "zdroj_metakognicie_id": zdroj_meta_id,
                    "počiatočná_neistota": neistota,
                    "metakognitívna_evaluácia": dict(last_eval or {}),
                },
            }

    def ukonci(self) -> None:
        self.zivotny_cyklus.ukonci()
        self.udalosti.zapis("system.ukoncenie", "orchestrator")
