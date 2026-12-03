# -*- coding: ascii -*-
"""Generates tiny stub ONNX models for server/tests/test_infer.py (run once with ml/.venv):

    ml\\.venv\\Scripts\\python.exe server\\tests\\fixtures\\infer\\make_fixtures.py

The stubs are constant-output graphs that still consume the image input, so they exercise
the whole HTTP path (decode, preprocess, session, postprocess) without real weights:
- device_type: always "powerbank" with confidence 0.999;
- digits: CTC-constant logprobs, "75" + "%" in the display set, blank only otherwise;
- charge_led: 3 of 4 LEDs lit, confidence 0.9 (led set) or 0.3 (none set).
Three manifest dirs come out: display/, led/, none/ (server/infer.py picks via SVITLO_MODELS_DIR).
"""
import json
from pathlib import Path

import numpy as np
import onnx
from onnx import TensorProto, helper, numpy_helper

HERE = Path(__file__).resolve().parent
LOG = np.log(0.999).astype(np.float32)
LOG_LOW = np.log(0.0005).astype(np.float32)
CHARSET = "0123456789%.:-"


def const_output_graph(
    name: str, input_name: str, input_shape: list[int], out_name: str, value: np.ndarray
) -> onnx.ModelProto:
    """A graph that adds zero (input - input) to a constant, so the input is really consumed."""
    out = helper.make_tensor_value_info(out_name, TensorProto.FLOAT, list(value.shape))
    nodes = [
        helper.make_node("Constant", [], ["_const_v"], value=numpy_helper.from_array(value, "_const_v")),
        helper.make_node("ReduceSum", [input_name], ["_sum"], keepdims=0),
        helper.make_node("Sub", ["_sum", "_sum"], ["_zero"]),
        helper.make_node("Add", ["_const_v", "_zero"], [out_name]),
    ]
    inp = helper.make_tensor_value_info(input_name, TensorProto.FLOAT, input_shape)
    graph = helper.make_graph(nodes, name, [inp], [out])
    model = helper.make_model(graph, opset_imports=[helper.make_opsetid("", 17)], producer_name="test-fixtures")
    model.ir_version = 8
    onnx.checker.check_model(model)
    return model


def ctc_row(active: int) -> np.ndarray:
    row = np.full((len(CHARSET) + 1,), LOG_LOW, np.float32)
    row[active] = LOG
    return row


def digit_logprobs(steps: list[int]) -> np.ndarray:
    # [steps, classes] constant, broadcast to [1, steps, classes] by the graph shape
    return np.stack([ctc_row(a) for a in steps]).astype(np.float32)


def led_probs(lit_conf: float, lit: int, total: int) -> np.ndarray:
    p = np.full((10,), 0.025, np.float32)
    p[lit] = np.float32(lit_conf)
    p[6 + (total - 2)] = np.float32(0.9)
    return p.reshape(1, 10)


def device_logits() -> np.ndarray:
    # distinct values, so the top3 order powerbank > power_station > laptop is deterministic
    p = np.full((1, 10), 1.0, np.float32)
    p[0, 0], p[0, 1], p[0, 2] = 9.0, 3.0, 2.0
    return p


def write_set(set_name: str, digit_steps: list[int], lit_conf: float) -> None:
    out = HERE / set_name
    out.mkdir(parents=True, exist_ok=True)
    models = [
        {
            "name": "device_type",
            "file": "device_type.onnx",
            "model": const_output_graph("device_type_stub", "image", [1, 3, 224, 224], "logits", device_logits()),
            "manifest": {
                "name": "device_type",
                "version": "stub",
                "file": "device_type.onnx",
                "input": {"name": "image", "shape": [1, 3, 224, 224]},
                "output": {"name": "logits"},
                "threshold": 0.6,
            },
        },
        {
            "name": "digits",
            "file": "digits.onnx",
            "model": const_output_graph(
                "digits_stub", "image", [1, 1, 64, 192], "logprobs", digit_logprobs(digit_steps)[None]
            ),
            "manifest": {
                "name": "digits",
                "version": "stub",
                "file": "digits.onnx",
                "input": {"name": "image", "shape": [1, 1, 64, 192]},
                "output": {"name": "logprobs", "charset": CHARSET},
            },
        },
        {
            "name": "charge_led",
            "file": "charge_led.onnx",
            "model": const_output_graph("charge_led_stub", "image", [1, 3, 64, 64], "probs", led_probs(lit_conf, 3, 4)),
            "manifest": {
                "name": "charge_led",
                "version": "stub",
                "file": "charge_led.onnx",
                "input": {"name": "image", "shape": [1, 3, 64, 64]},
                "output": {"name": "probs"},
            },
        },
    ]
    for m in models:
        onnx.save(m["model"], str(out / m["file"]))
    manifest = {"schema": 1, "models": [m["manifest"] for m in models]}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    print(f"wrote {out}")


# "75" + "%": blank, 7 (index 8), blank, 5 (index 6), blank, % (index 11), blank, blank
write_set("display", [0, 8, 0, 6, 0, 11, 0, 0], lit_conf=0.9)
write_set("led", [0] * 8, lit_conf=0.9)
write_set("none", [0] * 8, lit_conf=0.3)
