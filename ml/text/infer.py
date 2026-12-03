"""Runtime inference for Model 4 (outage_text): ONNXRuntime or pure-Python sparse linear backend.

Both backends consume the exact same feature pipeline (ml/text/features.py) and entity extractor
(ml/text/entities.py), producing identical predictions (< 1e-4 logit difference).
"""

from __future__ import annotations

import json
import math
from datetime import date
from pathlib import Path
from typing import Any

from ml.text.entities import extract_contract_entities
from ml.text.features import CLASSES, FeatureSpec

DEFAULT_MODELS_DIR = Path(__file__).resolve().parents[1] / "models"


def _softmax(logits: list[float]) -> list[float]:
    m = max(logits)
    exps = [math.exp(x - m) for x in logits]
    total = sum(exps)
    return [v / total for v in exps]


class OutageTextModel:
    """Loaded Model 4 classifier + entity extractor matching docs/CONTRACTS.md section 5."""

    def __init__(
        self,
        spec: FeatureSpec,
        *,
        classes: tuple[str, ...] = CLASSES,
        onnx_path: Path | None = None,
        weights: list[list[float]] | None = None,
        bias: list[float] | None = None,
        prefer_onnx: bool = True,
    ) -> None:
        self.spec = spec
        self.classes = tuple(classes)
        self._ort_session = None
        self._ort_input_name: str | None = None
        self._weights = weights
        self._bias = bias

        if prefer_onnx and onnx_path is not None and onnx_path.is_file():
            try:
                import onnxruntime as ort  # type: ignore[import-untyped]

                so = ort.SessionOptions()
                so.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
                self._ort_session = ort.InferenceSession(str(onnx_path), so, providers=["CPUExecutionProvider"])
                self._ort_input_name = self._ort_session.get_inputs()[0].name
            except ImportError:
                self._ort_session = None

        if self._ort_session is None and (self._weights is None or self._bias is None):
            raise RuntimeError("Neither onnxruntime + ONNX model nor linear weights are available")

    @property
    def backend(self) -> str:
        return "onnxruntime" if self._ort_session is not None else "sparse_python"

    @classmethod
    def load(
        cls,
        models_dir: Path | str = DEFAULT_MODELS_DIR,
        *,
        prefer_onnx: bool = True,
    ) -> OutageTextModel:
        base = Path(models_dir)
        vocab_path = base / "outage_text_vocab.json"
        if not vocab_path.is_file():
            raise FileNotFoundError(f"outage_text vocab not found at {vocab_path}")
        vocab_data = json.loads(vocab_path.read_text(encoding="utf-8"))
        spec = FeatureSpec.from_dict(vocab_data["features"])
        classes = tuple(vocab_data.get("classes", CLASSES))

        onnx_path = base / "outage_text.onnx"
        weights_path = base / "outage_text_weights.json"
        weights = None
        bias = None
        if weights_path.is_file():
            wdata = json.loads(weights_path.read_text(encoding="utf-8"))
            weights = wdata["coef"]
            bias = wdata["intercept"]

        return cls(
            spec,
            classes=classes,
            onnx_path=onnx_path if onnx_path.is_file() else None,
            weights=weights,
            bias=bias,
            prefer_onnx=prefer_onnx,
        )

    def predict_logits(self, text: str) -> list[float]:
        sparse = self.spec.vectorize_sparse(text)
        if self._ort_session is not None and self._ort_input_name is not None:
            import numpy as np

            vec = np.zeros((1, self.spec.num_features), dtype=np.float32)
            for idx, val in sparse:
                vec[0, idx] = val
            out = self._ort_session.run(None, {self._ort_input_name: vec})[0]
            return [float(x) for x in out[0]]

        assert self._weights is not None and self._bias is not None
        logits = list(self._bias)
        for cls_idx, row in enumerate(self._weights):
            acc = logits[cls_idx]
            for feat_idx, val in sparse:
                acc += row[feat_idx] * val
            logits[cls_idx] = acc
        return logits

    def predict_proba(self, text: str) -> dict[str, float]:
        probs = _softmax(self.predict_logits(text))
        return {name: prob for name, prob in zip(self.classes, probs, strict=True)}

    def classify(
        self,
        text: str,
        *,
        default_region: str | None = None,
        published_date: date | None = None,
    ) -> dict[str, Any]:
        probs = _softmax(self.predict_logits(text))
        best_idx = max(range(len(probs)), key=probs.__getitem__)
        msg_type = self.classes[best_idx]
        confidence = round(float(probs[best_idx]), 4)
        entities = extract_contract_entities(
            text,
            default_region=default_region,
            published_date=published_date,
            msg_type=msg_type,
        )
        return {
            "type": msg_type,
            "entities": entities,
            "confidence": confidence,
        }
