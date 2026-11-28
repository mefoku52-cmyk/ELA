"""Diagnostika komponentov a toku."""
from __future__ import annotations

from typing import Any

from pozorovatelnost.zaznamy.logger import StrukturovanyLogger
from pozorovatelnost.metryky.metriky import ZberacMetrik
from jadro.spolocne.udalosti import SberacUdalosti


class Diagnostika:
    def __init__(self, logger: StrukturovanyLogger, metriky: ZberacMetrik, udalosti: SberacUdalosti) -> None:
        self.logger = logger
        self.metriky = metriky
        self.udalosti = udalosti

    def stav(self, komponenty: dict[str, Any] | None = None) -> dict[str, Any]:
        return {
            "logy": len(self.logger.zaznamy),
            "udalosti": len(self.udalosti.udalosti),
            "metryky": self.metriky.suhrn(),
            "komponenty": komponenty or {},
        }

    def posledne_chyby(self, limit: int = 10) -> list[dict[str, Any]]:
        chyby = [z for z in self.logger.zaznamy if z.uroven == "ERROR"]
        return [z.__dict__ for z in chyby[-limit:]]
