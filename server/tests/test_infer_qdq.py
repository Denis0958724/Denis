"""T-138: every onnxruntime session of /v1/infer/* runs with QDQ fusion disabled.

The shipped INT8 models are QDQ graphs; fused into integer kernels they answer differently on
CPUs without VNNI (u8s8 saturation). On the hosted server that broke the Chernihiv schedule
photos (94 % -> 17 % of cells on the D3 test split). Unfused, the convolutions run in float and
match the measured numbers on every CPU.
"""

from __future__ import annotations

from pathlib import Path

import pytest

pytest.importorskip("numpy", reason="server/requirements-infer.txt")
pytest.importorskip("PIL", reason="server/requirements-infer.txt")
pytest.importorskip("onnxruntime", reason="server/requirements-infer.txt")

from server.infer import Recognizer, reset_recognizer  # noqa: E402

FIXTURES = Path(__file__).parent / "fixtures" / "infer"


@pytest.mark.parametrize("name", ["device_type", "digits", "charge_led"])
def test_recognizer_sessions_are_unfused(monkeypatch: pytest.MonkeyPatch, name: str) -> None:
    monkeypatch.setenv("SVITLO_MODELS_DIR", str(FIXTURES / "display"))
    reset_recognizer()
    try:
        _np, session, _entry = Recognizer()._session(name)
        assert session.get_session_options().get_session_config_entry("session.disable_quant_qdq") == "1"
    finally:
        reset_recognizer()
