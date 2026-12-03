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


if __name__ == "__main__":
    export_onnx.quantize = quantize_ascii
    sys.argv = ["export_onnx.py"] + sys.argv[1:]
    export_onnx.main()
