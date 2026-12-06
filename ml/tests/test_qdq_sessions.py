"""T-138: the server-side parser sessions must not fuse the INT8 QDQ models.

digits_tables, digits and table_seg are QDQ graphs. Fused into integer kernels, onnxruntime gives
CPU-dependent answers (u8s8 sums saturate on CPUs without VNNI): on the hosted server the
Chernihiv test cards fell from 94 % to 17 % of cells while the same code read them on the
development machine. With session.disable_quant_qdq the convolutions run in float and agree
everywhere. These tests pin the option on every session the schedule parser builds. Run from ml/:
    .venv/Scripts/python.exe -m unittest tests.test_qdq_sessions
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


@unittest.skipUnless(_has_ort() and (MODELS / "manifest.json").is_file(), "needs onnxruntime and ml/models")
class QdqFusionIsOff(unittest.TestCase):
    def test_digit_reader_sessions_are_unfused(self) -> None:
        from schedparse.pipeline import _onnx_session

        for name in ("digits_tables", "digits"):
            session, _entry = _onnx_session(MODELS, name)
            self.assertEqual(session.get_session_options().get_session_config_entry(KEY), "1", name)

    def test_segmentation_session_is_unfused(self) -> None:
        from schedparse.pipeline import _manifest_entry
        from schedparse.segparse import SegParser

        entry = _manifest_entry(MODELS, "table_seg")
        parser = SegParser(onnx_path=MODELS / entry["file"])
        self.assertEqual(parser.sess.get_session_options().get_session_config_entry(KEY), "1")


if __name__ == "__main__":
    unittest.main()
