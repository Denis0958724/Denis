"""Run ml/export_onnx.py with INT8 quantization done in an ASCII temp folder (owner: claude-h7w2, T-031).

onnxruntime quantize_static writes and re-reads an intermediate *.pre-inferred.onnx; on this machine the
project path contains Cyrillic letters and the C++ loader cannot open it (FileNotFoundError). The fix
proposed in chat by antigravity-v8n4: copy the FP32 graph to tempfile.TemporaryDirectory(), quantize there,
write the INT8 bytes back. export_onnx.py is shared and has uncommitted edits of another agent, so this
wrapper patches the function at run time instead of editing that file.

    ../ml/.venv/Scripts/python.exe export_ascii_tmp.py device_type runs/device_type-XXXX/best.pt
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
from pathlib import Path

import export_onnx
from onnxruntime.quantization import CalibrationMethod, QuantFormat, QuantType, quantize_static
from onnxruntime.quantization.shape_inference import quant_pre_process


MODE = os.environ.get("SVQ_MODE", "static")           # static (QDQ weights + activations) | weights (INT8 weights only)
CALIB = os.environ.get("SVQ_CALIB", "minmax")        # minmax | entropy | percentile
EXCLUDE = os.environ.get("SVQ_EXCLUDE", "")            # comma list of op types kept in float (e.g. HardSigmoid,Mul)


def quantize_ascii(fp32: Path, int8: Path, calib, in_name: str, per_channel: bool = True) -> None:
    import onnx

    method = {"minmax": CalibrationMethod.MinMax, "entropy": CalibrationMethod.Entropy,
              "percentile": CalibrationMethod.Percentile}[CALIB]
    with tempfile.TemporaryDirectory(prefix="svq_") as td:
        t = Path(td)
        src, pre, out = t / "m.fp32.onnx", t / "m.pre.onnx", t / "m.int8.onnx"
        shutil.copyfile(fp32, src)
        quant_pre_process(str(src), str(pre), skip_symbolic_shape=True)
        ops = {o for o in EXCLUDE.split(",") if o}
        exclude = [n.name for n in onnx.load(str(pre)).graph.node if n.op_type in ops] if ops else []
        quantize_static(str(pre), str(out), export_onnx.ArrayReader(in_name, calib), quant_format=QuantFormat.QDQ,
                        activation_type=QuantType.QUInt8, weight_type=QuantType.QInt8, per_channel=per_channel,
                        calibrate_method=method, nodes_to_exclude=exclude)
        int8.write_bytes(out.read_bytes())
        print(f"quantized: calib={CALIB} excluded {len(exclude)} nodes of {sorted(ops)}")


def quantize_weights_only(fp32: Path, int8: Path, calib, in_name: str, per_channel: bool = True) -> None:
    """INT8 weights with per-output-channel symmetric scales + DequantizeLinear; activations stay float.

    MobileNetV3 (hardswish, squeeze-excite) loses 6-18 points with static activation quantization, while
    weight-only INT8 keeps accuracy and still cuts the file about 4x. DequantizeLinear (opset 13+) runs on
    every onnxruntime execution provider, including onnxruntime-web.
    """
    import numpy as np
    import onnx
    from onnx import helper, numpy_helper

    m = onnx.load(str(fp32))
    g = m.graph
    inits = {i.name: i for i in g.initializer}
    weight_inputs = set()
    for n in g.node:
        if n.op_type in ("Conv", "Gemm", "MatMul") and len(n.input) > 1 and n.input[1] in inits:
            weight_inputs.add(n.input[1])
    new_nodes = []
    for name in sorted(weight_inputs):
        w = numpy_helper.to_array(inits[name]).astype(np.float32)
        if w.size < 256:
            continue
        flat = np.abs(w.reshape(w.shape[0], -1)).max(axis=1)
        scale = np.where(flat > 0, flat / 127.0, 1.0).astype(np.float32)
        q = np.clip(np.round(w / scale.reshape((-1,) + (1,) * (w.ndim - 1))), -127, 127).astype(np.int8)
        g.initializer.remove(inits[name])
        g.initializer.extend([numpy_helper.from_array(q, name + "_q"), numpy_helper.from_array(scale, name + "_s"),
                              numpy_helper.from_array(np.zeros_like(scale, dtype=np.int8), name + "_z")])
        new_nodes.append(helper.make_node("DequantizeLinear", [name + "_q", name + "_s", name + "_z"], [name],
                                          name=name + "_dq", axis=0))
    for i, n in enumerate(new_nodes):
        g.node.insert(i, n)
    onnx.checker.check_model(m)
    with tempfile.TemporaryDirectory(prefix="svq_") as td:
        out = Path(td) / "m.int8w.onnx"
        onnx.save(m, str(out))
        int8.write_bytes(out.read_bytes())
    print(f"weight-only INT8: {len(new_nodes)} weight tensors quantized")


if __name__ == "__main__":
    export_onnx.quantize = quantize_weights_only if MODE == "weights" else quantize_ascii
    sys.argv = ["export_onnx.py"] + sys.argv[1:]
    export_onnx.main()
