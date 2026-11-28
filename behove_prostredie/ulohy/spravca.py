"""Správa úloh s timeoutom a kontrolovaným opakovaním."""
from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any, Callable


@dataclass
class VysledokUlohy:
    uspesna: bool
    pokusy: int
    vystup: Any = None
    chyba: str | None = None


class SpravcaUloh:
    def spusti_s_opakovanim(self, funkcia: Callable[[], Any], max_pokusov: int = 2, oneskorenie_s: float = 0.0, timeout_s: float | None = None) -> VysledokUlohy:
        pokusy = 0
        chyba = None
        while pokusy < max(1, max_pokusov):
            pokusy += 1
            start = time.monotonic()
            try:
                vystup = funkcia()
                if timeout_s is not None and (time.monotonic() - start) > timeout_s:
                    raise TimeoutError("Timeout úlohy")
                return VysledokUlohy(True, pokusy, vystup=vystup)
            except Exception as e:
                chyba = str(e)
                if pokusy >= max_pokusov:
                    break
                if oneskorenie_s > 0:
                    time.sleep(min(oneskorenie_s, 0.01))
        return VysledokUlohy(False, pokusy, chyba=chyba)
