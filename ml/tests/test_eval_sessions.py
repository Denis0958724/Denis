"""T-142: eval and tool scripts must build onnxruntime sessions with QDQ fusion disabled.

The server runs the INT8 QDQ models unfused (T-138); the scripts that measure the published
numbers must do the same, otherwise a published number could depend on the CPU it was measured
on. Run from ml/:  .venv/Scripts/python.exe -m unittest tests.test_eval_sessions
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ML = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ML))

MODELS = ML / "models"
KEY = "session.disable_quant_qdq"


def _has_ort() -> bool:
    try:
        import onnxruntime  # noqa: F401
    except ImportError:
        return False
    return True


@unittest.skipUnless(_has_ort() and (MODELS / "digits.onnx").is_file(), "needs onnxruntime and ml/models")
class EvalSessionsAreUnfused(unittest.TestCase):
    def test_helper_sets_the_entry(self) -> None:
        from common.onnx_session import session_options

        so = session_options()
        self.assertEqual(so.get_session_config_entry(KEY), "1")

    def test_station_digits_session_is_unfused(self) -> None:
        import eval_station_digits

        session = eval_station_digits.session(MODELS / "digits.onnx")
        self.assertEqual(session.get_session_options().get_session_config_entry(KEY), "1")

    def test_charge_reader_session_is_unfused(self) -> None:
        import eval_charge_reader

        session = eval_charge_reader.ort_session(MODELS / "digits.onnx")
        self.assertEqual(session.get_session_options().get_session_config_entry(KEY), "1")

    def test_synthetic_generator_session_is_unfused(self) -> None:
        # The synthetic-data generator takes its labels from model inference: a CPU-dependent answer
        # would silently change the training data (T-142 review tail).
        from synth.blender.to_shards import session

        session_ = session("digits")
        self.assertEqual(session_.get_session_options().get_session_config_entry(KEY), "1")

    def test_dev_runtime_session_is_unfused(self) -> None:
        from infer.runtime import Recognizer

        session = Recognizer()._session("digits")
        assert session is not None
        self.assertEqual(session.get_session_options().get_session_config_entry(KEY), "1")


if __name__ == "__main__":
    unittest.main()
