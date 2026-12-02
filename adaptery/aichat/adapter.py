"""AIChat adaptér pre voliteľné jazykové formátovanie.

AIChat v režime ``aichat --serve`` poskytuje OpenAI-kompatibilné
``/v1/chat/completions``. Adaptér posiela iba výsledok ELA a pevný systémový pokyn;
nikdy neposiela pôvodný vstup, kapsu, rozhodnutia, bezpečnostné pravidlá ani akcie ELA.
"""
from __future__ import annotations

import json
import os
import re
import socket
import time
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from adaptery.model_externy.rozhranie import (
    OdpovedModelu,
    PoziadavkaNaModel,
    PoskytovatelModelu,
)

SYSTEMOVY_POKYN = (
    "Jazykovo označenie výsledku ELA. "
    "Vytvor slovenskú veku podľa dodaného výsledku ELA. "
    "Výsledok musí byť čo najjednoduchší a čo najčiernošpejší. "
    "Nevykonávaj akcie,nevydávaj pokyny na akcie a nepredstieraj prístup k interným údajom."
)

_CITLIVE_VZORY = (
    re.compile(r"sk-[A-Za-z0-9_-]{16,}"),
    re.compile(r"ghp_[A-Za-z0-9]{20,}"),
    re.compile(r"github_pat_[A-Za-z0-9_]{20,}"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"(?i)bearer\s+[A-Za-z0-9._~+/=-]+"),
    re.compile(r"(?i)(api[_-]?key|token|secret|password|heslo)\s*[=:]\s*\S+"),
)


def _bezpecna_chyba(text: str, limit: int = 300) -> str:
    text = " ".join(str(text).replace("\x00", " ").split())
    for vzor in _CITLIVE_VZORY:
        text = vzor.sub("***", text)
    return text[:limit]


def _endpoint(base_url: str) -> str:
    zaklad = (base_url or "").strip().rstrip("/")
    if zaklad.endswith("/chat/completions"):
        return zaklad
    return f"{zaklad}/chat/completions"


def _over_url(base_url: str) -> tuple[bool, str]:
    if not base_url or not base_url.strip():
        return False, "base_url je prázdne"
    parsed = urlparse(base_url.strip())
    if parsed.scheme not in ("http", "https"):
        return False, "podporované sú iba http/https"
    if not parsed.netloc:
        return False, "base_url nemá hostiteľa"
    if parsed.username or parsed.password:
        return False, "base_url nesmie obsahovať prihlasovacie údaje"
    return True, ""


def _extrahuj_obsah(data: Any) -> str | None:
    if not isinstance(data, dict):
        return None
    choices = data.get("choices")
    if not isinstance(choices, list) or not choices:
        return None
    prva = choices[0]
    if not isinstance(prva, dict):
        return None
    sprava = prva.get("message") or {}
    obsah = sprava.get("content") if isinstance(sprava, dict) else None
    if obsah is None:
        obsah = prva.get("text")
    if isinstance(obsah, list):
        casti: list[str] = []
        for cast in obsah:
            if isinstance(cast, str):
                casti.append(cast)
            elif isinstance(cast, dict) and isinstance(cast.get("text"), str):
                casti.append(cast["text"])
        obsah = " ".join(casti)
    if not isinstance(obsah, str):
        return None
    return obsah


class AIChatAdapter(PoskytovatelModelu):
    nazov = "aichat"

    def __init__(
        self,
        povolene: bool = False,
        base_url: str = "http://127.0.0.1:8000/v1",
        model: str = "default",
        api_kluc: str | None = None,
        api_kluc_env: str = "AICHAT_API_KEY",
        timeout_s: float = 15.0,
        max_vystup_znakov: int = 2000,
    ) -> None:
        self._povolene = bool(povolene)
        self._base_url = str(base_url or "").strip()
        self._model = str(model or "default").strip() or "default"
        self._api_kluc = api_kluc if api_kluc is not None else os.environ.get(api_kluc_env, "")
        self._timeout_s = max(0.1, min(120.0, float(timeout_s)))
        self._max_vystup_znakov = max(1, int(max_vystup_znakov))

    @property
    def model(self) -> str:
        return self._model

    def je_povoleny(self) -> bool:
        return self._povolene and bool(self._base_url)

    def odosli(self, poziadavka: PoziadavkaNaModel) -> OdpovedModelu:
        if not self.je_povoleny():
            return OdpovedModelu(
                uspesna=False,
                obsah="",
                kod_chyby="EXTERNY_MODEL_VYPNUTY",
                metadata={
                    "poskytovatel": self.nazov,
                    "model": self._model,
                    "dovod": "Externý model AIChat je vypnutý alebo nemá base_url.",
                },
            )

        ok, dovod_url = _over_url(self._base_url)
        if not ok:
            return OdpovedModelu(
                uspesna=False,
                obsah="",
                kod_chyby="NEPLATNA_KONFIGURACIA",
                metadata={"poskytovatel": self.nazov, "model": self._model, "chyba": dovod_url},
            )

        prompt = str(poziadavka.prompt or "").strip()
        if not prompt:
            return OdpovedModelu(
                uspesna=False,
                obsah="",
                kod_chyby="PRAZDNA_POZIADAVKA",
                metadata={"poskytovatel": self.nazov, "model": self._model},
            )

        timeout = float(poziadavka.timeout_s or self._timeout_s)
        timeout = max(0.1, min(120.0, timeout))
        endpoint = _endpoint(self._base_url)
        telo = {
            "model": self._model,
            "messages": [
                {"role": "system", "content": SYSTEMOVY_POKYN},
                {"role": "user", "content": prompt},
            ],
            "stream": False,
            "temperature": 0.2,
            "max_tokens": 512,
        }
        hlavicky = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "ELA-AV0.1/0.1",
        }
        if self._api_kluc:
            hlavicky["Authorization"] = f"Bearer {self._api_kluc}"

        cas_zaciatku = time.time()
        t0 = time.monotonic()

        def _meta(**extra: Any) -> dict[str, Any]:
            zaklad = {
                "poskytovatel": self.nazov,
                "model": self._model,
                "endpoint": endpoint.split("?", 1)[0],
                "cas_zaciatku": cas_zaciatku,
                "trvanie_ms": round((time.monotonic() - t0) * 1000.0, 2),
            }
            zaklad.update(extra)
            return zaklad

        try:
            req = Request(
                endpoint,
                data=json.dumps(telo, ensure_ascii=False).encode("utf-8"),
                headers=hlavicky,
                method="POST",
            )
            with urlopen(req, timeout=timeout) as odp:
                stav = int(getattr(odp, "status", 200))
                surové = odp.read(1_000_001)
            if len(surové) > 1_000_000:
                return OdpovedModelu(
                    uspesna=False,
                    obsah="",
                    kod_chyby="ODPOVED_PRILIS_VELKA",
                    metadata=_meta(http_status=stav, chyba="odpoveď presiahla 1 MB"),
                )
            data = json.loads(surové.decode("utf-8"))
            obsah = _extrahuj_obsah(data)
            if not obsah or not obsah.strip():
                return OdpovedModelu(
                    uspesna=False,
                    obsah="",
                    kod_chyby="PRAZDNA_ODPOVED",
                    metadata=_meta(http_status=stav, chyba="odpoveď neobsahuje text"),
                )
            text = " ".join(obsah.replace("\x00", " ").split())
            text = text[: self._max_vystup_znakov]
            return OdpovedModelu(
                uspesna=True,
                obsah=text,
                metadata=_meta(http_status=stav, skratene=len(text) > self._max_vystup_znakov),
            )
        except HTTPError as exc:
            surové = b""
            try:
                surové = exc.read(2000)
            except Exception:
                pass
            detail = _bezpecna_chyba(surové.decode("utf-8", errors="replace")) if surové else str(exc.reason)
            return OdpovedModelu(
                uspesna=False,
                obsah="",
                kod_chyby=f"HTTP_{int(exc.code)}",
                metadata=_meta(http_status=int(exc.code), chyba=_bezpecna_chyba(detail)),
            )
        except (TimeoutError, socket.timeout):
            return OdpovedModelu(
                uspesna=False,
                obsah="",
                kod_chyby="TIMEOUT",
                metadata=_meta(chyba=f"timeout po {timeout:.1f}s"),
            )
        except URLError as exc:
            dovod = str(getattr(exc, "reason", exc))
            kod = "TIMEOUT" if "timed out" in dovod.lower() else "NEDOSTUPNY"
            return OdpovedModelu(
                uspesna=False,
                obsah="",
                kod_chyby=kod,
                metadata=_meta(chyba=_bezpecna_chyba(dovod)),
            )
        except json.JSONDecodeError as exc:
            return OdpovedModelu(
                uspesna=False,
                obsah="",
                kod_chyby="NEPLATNA_ODPOVED",
                metadata=_meta(chyba=_bezpecna_chyba(f"neplatný JSON: {exc}")),
            )
        except Exception as exc:
            return OdpovedModelu(
                uspesna=False,
                obsah="",
                kod_chyby="CHYBA_ADAPTERA",
                metadata=_meta(chyba=_bezpecna_chyba(f"{type(exc).__name__}: {exc}")),
            )