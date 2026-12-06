"""Session options for the eval and tool scripts: keep INT8 QDQ graphs unfused.

The server always runs the INT8 models unfused (`session.disable_quant_qdq=1`, T-138): fused into
integer kernels they can answer differently on a CPU without VNNI. The scripts that measure the
published numbers must therefore build their sessions the same way (T-142), otherwise a number
could depend on the machine it was measured on.
"""
from __future__ import annotations

KEY = "session.disable_quant_qdq"


def unfuse(so):
    """Add the QDQ-unfusion entry to an onnxruntime SessionOptions object and return it."""
    so.add_session_config_entry(KEY, "1")
    return so


def session_options(intra_threads: int = 2):
    """SessionOptions with the QDQ-unfusion entry already set."""
    import onnxruntime as ort

    so = ort.SessionOptions()
    so.intra_op_num_threads = intra_threads
    return unfuse(so)
