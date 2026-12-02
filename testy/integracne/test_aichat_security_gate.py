from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from adaptery.model_externy.rozhranie import OdpovedModelu
from behove_prostredie.orchestrator import SystemELA


def _write_config(root: Path, security_enabled: bool, model_enabled: bool) -> None:
    config = root / "konfiguracia" / "vychodzie_hodnoty.toml"
    config.parent.mkdir(parents=True, exist_ok=True)
    config.write_text(
        "[bezpecnost]\n"
        f"externe_modely = {str(security_enabled).lower()}\n"
        "hardverove_akcie = false\n"
        "vyzadovat_schvalenie_akcie = true\n"
        "rezim_len_na_citanie = true\n"
        "[externy_model]\n"
        f"povoleny = {str(model_enabled).lower()}\n"
        "model = 'test'\n"
        "timeout_s = 1.0\n"
        "max_vystup_znakov = 2000\n"
        "base_url = 'http://127.0.0.1:8000/v1'\n",
        encoding="utf-8",
    )


def test_aichat_vyzaduje_oba_prepinace_a_zostava_mimo_internej_odpovede():
    for security_enabled in (False, True):
        for model_enabled in (False, True):
            with TemporaryDirectory() as td:
                root = Path(td)
                _write_config(root, security_enabled, model_enabled)
                with patch("adaptery.aichat.adapter.AIChatAdapter") as adapter_class:
                    adapter = adapter_class.return_value
                    adapter.odosli.return_value = OdpovedModelu(True, "EXTERNÁ PREZENTÁCIA")
                    system = SystemELA(root, testovaci_rezim=True)
                    result = system.spracuj_pozadavku("Pôvodná požiadavka", "rel-test")

                expected_enabled = security_enabled and model_enabled
                assert adapter_class.called is expected_enabled
                if expected_enabled:
                    adapter.odosli.assert_called_once()
                    request = adapter.odosli.call_args.args[0]
                    assert request.prompt == result.odpoved
                    assert result.metadata["ai_vystup"] == "EXTERNÁ PREZENTÁCIA"
                    assert result.odpoved != "EXTERNÁ PREZENTÁCIA"
                else:
                    assert "ai_vystup" not in result.metadata
