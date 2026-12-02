from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from behove_prostredie.executor.executor import StavAkcie, VysledokAkcie
from behove_prostredie.orchestrator import SystemELA


def test_citanie_s_obsahom_null_sa_nepovazuje_za_uspech_ani_neuklada():
    with TemporaryDirectory() as td:
        root = Path(td)
        (root / "konfiguracia").mkdir()
        (root / "konfiguracia" / "vychodzie_hodnoty.toml").write_text(
            "[bezpecnost]\nexterne_modely=false\nhardverove_akcie=false\n"
            "[sukromie]\ndlhodoba_pamat_povolena=true\n",
            encoding="utf-8",
        )
        system = SystemELA(root, testovaci_rezim=False)
        fake = VysledokAkcie("exec-1", "akcia-1", StavAkcie.USPESNA.value, "ok", {"obsah": None})
        with patch.object(system.executor, "vykonaj", return_value=fake):
            result = system.spracuj_pozadavku("precitaj subor")
        step = next(k for k in result.kroky if k.nazov_kroku == "vykonanie")
        eval_step = next(k for k in result.kroky if k.nazov_kroku == "vyhodnotenie")
        memory_step = next(k for k in result.kroky if k.nazov_kroku == "dlhodoba_pamat")
        assert step.uspesny is False
        assert eval_step.uspesny is False
        assert memory_step.vystup.get("ulozene") is False
        assert result.uspesna is False
