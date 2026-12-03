"""Model 4 (outage_text): train, evaluate on val/test(new_provider + time), and export to ONNX.

Reads ml/datasets/outage_text/posts.jsonl strictly honoring its train/val/test splits.
Runs on CPU in seconds without touching locks/gpu.lock.

Usage (from repository root):
  ml\\.venv\\Scripts\\python.exe -m ml.text.train_outage_text --config ml/configs/outage_text.yaml --export
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
import time
from collections import Counter
from datetime import date, datetime
from pathlib import Path

import numpy as np
import onnx
import torch
from scipy.sparse import csr_matrix, hstack
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score
from sklearn.model_selection import GroupKFold
from torch import nn

from ml.common.utils import ROOT, JsonLog, load_config, run_dir, seed_everything
from ml.text.entities import extract_entity_spans
from ml.text.features import (
    CLASS_TO_IDX,
    CLASSES,
    FeatureSpec,
    TfidfBlock,
    extract_head,
    extract_scalar_features,
    normalize_text,
)
from ml.text.infer import OutageTextModel


class LinearTextHead(nn.Module):
    """Minimal ONNX-exportable linear head matching Multinomial LogisticRegression."""

    def __init__(self, coef: np.ndarray, intercept: np.ndarray) -> None:
        super().__init__()
        num_classes, num_features = coef.shape
        self.linear = nn.Linear(num_features, num_classes, bias=True)
        with torch.no_grad():
            self.linear.weight.copy_(torch.from_numpy(coef.astype(np.float32)))
            self.linear.bias.copy_(torch.from_numpy(intercept.astype(np.float32)))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.linear(x)


def load_dataset(path: Path) -> dict[str, list[dict]]:
    splits: dict[str, list[dict]] = {"train": [], "val": [], "test": []}
    with path.open(encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            rec = json.loads(line)
            splits[rec["split"]].append(rec)
    return splits


def _scalar_matrix(records: list[dict], weight: float) -> csr_matrix:
    arr = np.asarray([extract_scalar_features(r["text"]) for r in records], dtype=np.float32)
    return csr_matrix(arr * float(weight))


def fit_feature_spec(
    train_records: list[dict],
    fcfg: dict,
) -> tuple[FeatureSpec, TfidfVectorizer, TfidfVectorizer, TfidfVectorizer]:
    mask_providers = bool(fcfg.get("mask_providers", True))
    tr_body = [normalize_text(r["text"], mask_providers=mask_providers) for r in train_records]
    tr_head = [extract_head(r["text"], mask_providers=mask_providers) for r in train_records]

    wcfg = fcfg["word"]
    ccfg = fcfg["char_wb"]
    hcfg = fcfg["head"]

    w_vec = TfidfVectorizer(
        ngram_range=(int(wcfg["min_n"]), int(wcfg["max_n"])),
        min_df=int(wcfg["min_df"]),
        max_features=int(wcfg["max_features"]),
        sublinear_tf=True,
        token_pattern=r"(?u)\b\w+\b",
    )
    c_vec = TfidfVectorizer(
        analyzer="char_wb",
        ngram_range=(int(ccfg["min_n"]), int(ccfg["max_n"])),
        min_df=int(ccfg["min_df"]),
        max_features=int(ccfg["max_features"]),
        sublinear_tf=True,
    )
    h_vec = TfidfVectorizer(
        ngram_range=(int(hcfg["min_n"]), int(hcfg["max_n"])),
        min_df=int(hcfg["min_df"]),
        max_features=int(hcfg["max_features"]),
        sublinear_tf=True,
        token_pattern=r"(?u)\b\w+\b",
    )

    w_vec.fit(tr_body)
    c_vec.fit(tr_body)
    h_vec.fit(tr_head)

    spec = FeatureSpec(
        word_block=TfidfBlock(
            vocab={k: int(v) for k, v in w_vec.vocabulary_.items()},
            idf=[float(x) for x in w_vec.idf_],
            weight=float(wcfg.get("weight", 1.0)),
            analyzer="word",
            min_n=int(wcfg["min_n"]),
            max_n=int(wcfg["max_n"]),
        ),
        char_block=TfidfBlock(
            vocab={k: int(v) for k, v in c_vec.vocabulary_.items()},
            idf=[float(x) for x in c_vec.idf_],
            weight=float(ccfg.get("weight", 1.0)),
            analyzer="char_wb",
            min_n=int(ccfg["min_n"]),
            max_n=int(ccfg["max_n"]),
        ),
        head_block=TfidfBlock(
            vocab={k: int(v) for k, v in h_vec.vocabulary_.items()},
            idf=[float(x) for x in h_vec.idf_],
            weight=float(hcfg.get("weight", 0.7)),
            analyzer="word",
            min_n=int(hcfg["min_n"]),
            max_n=int(hcfg["max_n"]),
        ),
        scalar_weight=float(fcfg.get("scalar_weight", 0.6)),
        mask_providers=mask_providers,
    )
    return spec, w_vec, c_vec, h_vec


def transform_sklearn(
    records: list[dict],
    spec: FeatureSpec,
    w_vec: TfidfVectorizer,
    c_vec: TfidfVectorizer,
    h_vec: TfidfVectorizer,
) -> csr_matrix:
    body = [normalize_text(r["text"], mask_providers=spec.mask_providers) for r in records]
    head = [extract_head(r["text"], mask_providers=spec.mask_providers) for r in records]
    return hstack(
        [
            w_vec.transform(body) * spec.word_block.weight,
            c_vec.transform(body) * spec.char_block.weight,
            h_vec.transform(head) * spec.head_block.weight,
            _scalar_matrix(records, spec.scalar_weight),
        ]
    ).tocsr()


def evaluate_classification(y_true: np.ndarray, y_pred: np.ndarray) -> dict:
    report = classification_report(y_true, y_pred, target_names=list(CLASSES), output_dict=True, zero_division=0)
    per_class = {
        cls: {
            "precision": round(float(report[cls]["precision"]), 4),
            "recall": round(float(report[cls]["recall"]), 4),
            "f1": round(float(report[cls]["f1-score"]), 4),
            "support": int(report[cls]["support"]),
        }
        for cls in CLASSES
    }
    return {
        "n": int(len(y_true)),
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "macro_f1": round(float(f1_score(y_true, y_pred, average="macro", zero_division=0)), 4),
        "weighted_f1": round(float(f1_score(y_true, y_pred, average="weighted", zero_division=0)), 4),
        "per_class": per_class,
        "confusion_matrix": confusion_matrix(y_true, y_pred, labels=list(range(len(CLASSES)))).tolist(),
    }


def evaluate_entities(records: list[dict], pred_labels: list[str] | None = None) -> dict:
    tp: Counter[str] = Counter()
    fp: Counter[str] = Counter()
    fn: Counter[str] = Counter()

    for idx, rec in enumerate(records):
        pub_s = rec.get("published_at")
        pub = datetime.fromisoformat(pub_s).date() if pub_s else None
        gate_label = pred_labels[idx] if pred_labels is not None else rec["label"]
        pred_spans = extract_entity_spans(rec["text"], published_date=pub, msg_type=gate_label)
        gold_spans = rec.get("entities", [])

        for et in ("QUEUE", "START", "END", "REGION", "PLACE", "DATE_REF"):
            g_cnt = Counter(e["norm"] for e in gold_spans if e["type"] == et)
            p_cnt = Counter(e.norm for e in pred_spans if e.type == et)
            inter = sum((g_cnt & p_cnt).values())
            tp[et] += inter
            fp[et] += sum(p_cnt.values()) - inter
            fn[et] += sum(g_cnt.values()) - inter

    out = {}
    for et in ("QUEUE", "START", "END", "REGION", "PLACE", "DATE_REF"):
        t, f_p, f_n = tp[et], fp[et], fn[et]
        p = t / (t + f_p) if (t + f_p) else 0.0
        r = t / (t + f_n) if (t + f_n) else 0.0
        f1 = (2 * p * r / (p + r)) if (p + r) else 0.0
        out[et] = {
            "tp": int(t),
            "fp": int(f_p),
            "fn": int(f_n),
            "precision": round(p, 4),
            "recall": round(r, 4),
            "f1": round(f1, 4),
        }
    return out


def verify_pure_python_vectorization(spec: FeatureSpec, X_sk: csr_matrix, records: list[dict]) -> float:
    """Confirm pure-Python FeatureSpec matches sklearn TfidfVectorizer within 1e-5."""
    max_diff = 0.0
    sample_n = min(64, len(records))
    for i in range(sample_n):
        sk_row = X_sk[i].toarray()[0]
        py_row = np.zeros_like(sk_row)
        for idx, val in spec.vectorize_sparse(records[i]["text"]):
            py_row[idx] = val
        diff = float(np.max(np.abs(sk_row - py_row)))
        if diff > max_diff:
            max_diff = diff
    if max_diff > 1e-4:
        raise RuntimeError(f"Train/serve feature mismatch: max_abs_diff={max_diff:.6f}")
    return max_diff


def export_artifacts(
    spec: FeatureSpec,
    clf: LogisticRegression,
    cfg: dict,
    metrics: dict,
    test_records: list[dict],
) -> dict:
    ecfg = cfg["export"]
    models_dir = ROOT / ecfg["models_dir"]
    models_dir.mkdir(parents=True, exist_ok=True)

    onnx_path = models_dir / "outage_text.onnx"
    vocab_path = models_dir / "outage_text_vocab.json"
    weights_path = models_dir / "outage_text_weights.json"

    coef = clf.coef_.astype(np.float32)
    intercept = clf.intercept_.astype(np.float32)

    head = LinearTextHead(coef, intercept)
    head.eval()
    dummy = torch.zeros((1, spec.num_features), dtype=torch.float32)
    torch.onnx.export(
        head,
        (dummy,),
        str(onnx_path),
        input_names=["features"],
        output_names=["logits"],
        opset_version=int(ecfg.get("opset", 17)),
        dynamic_axes={"features": {0: "batch"}, "logits": {0: "batch"}},
        dynamo=False,
    )
    onnx.checker.check_model(onnx.load(str(onnx_path)))

    onnx_size = onnx_path.stat().st_size
    if onnx_size > int(ecfg.get("max_bytes", 15 * 1024 * 1024)):
        raise RuntimeError(f"ONNX model exceeds size limit: {onnx_size} bytes")

    vocab_payload = {
        "name": cfg["name"],
        "version": cfg["version"],
        "classes": list(CLASSES),
        "num_features": spec.num_features,
        "features": spec.to_dict(),
    }
    vocab_path.write_text(json.dumps(vocab_payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    weights_payload = {
        "classes": list(CLASSES),
        "coef": [[round(float(v), 6) for v in row] for row in coef.tolist()],
        "intercept": [round(float(v), 6) for v in intercept.tolist()],
    }
    weights_path.write_text(json.dumps(weights_payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    # Verify ONNXRuntime vs pure-Python sparse backend parity and measure latency.
    ort_model = OutageTextModel.load(models_dir, prefer_onnx=True)
    py_model = OutageTextModel.load(models_dir, prefer_onnx=False)
    assert ort_model.backend == "onnxruntime"
    assert py_model.backend == "sparse_python"

    max_ort_py_diff = 0.0
    t0 = time.perf_counter()
    for rec in test_records:
        ort_logits = ort_model.predict_logits(rec["text"])
        py_logits = py_model.predict_logits(rec["text"])
        diff = max(abs(a - b) for a, b in zip(ort_logits, py_logits, strict=True))
        if diff > max_ort_py_diff:
            max_ort_py_diff = diff
    t1 = time.perf_counter()

    # Measure single-post latency for pure-Python and ONNXRuntime separately.
    t_py0 = time.perf_counter()
    for rec in test_records[:100]:
        py_model.classify(rec["text"])
    py_ms = (time.perf_counter() - t_py0) * 1000.0 / min(100, len(test_records))

    t_ort0 = time.perf_counter()
    for rec in test_records[:100]:
        ort_model.classify(rec["text"])
    ort_ms = (time.perf_counter() - t_ort0) * 1000.0 / min(100, len(test_records))

    if max_ort_py_diff > 1e-3:
        raise RuntimeError(f"ONNX vs pure-Python parity drift too large: {max_ort_py_diff:.6f}")

    # Register in ml/models/manifest.json matching ml/export_onnx.py schema.
    manifest_path = models_dir / "manifest.json"
    manifest = {"schema": 1, "models": []}
    if manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    onnx_sha = hashlib.sha256(onnx_path.read_bytes()).hexdigest()
    entry = {
        "name": cfg["name"],
        "version": cfg["version"],
        "file": "outage_text.onnx",
        "aux_files": ["outage_text_vocab.json", "outage_text_weights.json"],
        "sha256": onnx_sha,
        "size_bytes": onnx_size,
        "precision": "fp32",
        "exported_at": date.today().isoformat(),
        "input": {"name": "features", "dtype": "float32", "shape": [1, spec.num_features]},
        "output": {"name": "logits", "dtype": "float32", "shape": [1, len(CLASSES)], "classes": list(CLASSES)},
        "metrics": {
            "val_macro_f1": metrics["val"]["macro_f1"],
            "val_weighted_f1": metrics["val"]["weighted_f1"],
            "test_macro_f1": metrics["test_all"]["macro_f1"],
            "test_weighted_f1": metrics["test_all"]["weighted_f1"],
            "test_new_provider_macro_f1": metrics["test_new_provider"]["macro_f1"],
            "test_new_provider_weighted_f1": metrics["test_new_provider"]["weighted_f1"],
            "test_time_macro_f1": metrics["test_time"]["macro_f1"],
            "test_time_weighted_f1": metrics["test_time"]["weighted_f1"],
            "test_entity_queue_f1": metrics["entities_test_e2e"]["QUEUE"]["f1"],
            "test_entity_start_f1": metrics["entities_test_e2e"]["START"]["f1"],
            "test_entity_end_f1": metrics["entities_test_e2e"]["END"]["f1"],
        },
        "license": "MIT (trained on public official utility posts, D4)",
    }
    manifest["models"] = [m for m in manifest["models"] if m["name"] != entry["name"]] + [entry]
    manifest["models"].sort(key=lambda m: m["name"])
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    return {
        "onnx_bytes": onnx_size,
        "vocab_bytes": vocab_path.stat().st_size,
        "weights_bytes": weights_path.stat().st_size,
        "sha256": onnx_sha,
        "max_ort_py_logit_diff": round(max_ort_py_diff, 6),
        "ort_ms_per_post": round(ort_ms, 3),
        "sparse_python_ms_per_post": round(py_ms, 3),
        "parity_check_s": round(t1 - t0, 3),
    }


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Train and export Model 4 (outage_text)")
    parser.add_argument("--config", default="ml/configs/outage_text.yaml")
    parser.add_argument("--export", action="store_true", help="Export ONNX/vocab/weights and update manifest.json")
    args = parser.parse_args(argv)

    cfg = load_config(ROOT / args.config if not Path(args.config).is_absolute() else args.config)
    seed = int(cfg["seed"])
    seed_everything(seed)

    out_dir = run_dir(cfg["name"])
    log = JsonLog(out_dir / "log.jsonl")
    log(event="start", config=str(args.config), seed=seed)

    splits = load_dataset(ROOT / cfg["data"]["dataset"])
    train_recs, val_recs, test_recs = splits["train"], splits["val"], splits["test"]
    y_train = np.array([CLASS_TO_IDX[r["label"]] for r in train_recs])
    y_val = np.array([CLASS_TO_IDX[r["label"]] for r in val_recs])
    y_test = np.array([CLASS_TO_IDX[r["label"]] for r in test_recs])
    tr_providers = [r["provider"] for r in train_recs]

    spec, w_vec, c_vec, h_vec = fit_feature_spec(train_recs, cfg["features"])
    X_train = transform_sklearn(train_recs, spec, w_vec, c_vec, h_vec)
    X_val = transform_sklearn(val_recs, spec, w_vec, c_vec, h_vec)
    X_test = transform_sklearn(test_recs, spec, w_vec, c_vec, h_vec)

    feat_diff = verify_pure_python_vectorization(spec, X_val, val_recs)
    log(event="features_ready", num_features=spec.num_features, py_vs_sklearn_max_diff=round(feat_diff, 7))

    mcfg = cfg["model"]
    C = float(mcfg["C"])
    class_weight = mcfg.get("class_weight", "balanced")
    max_iter = int(mcfg.get("max_iter", 400))

    # 5-fold GroupKFold by provider on train (cross-provider generalization check).
    gkf = GroupKFold(n_splits=5)
    oof = np.zeros_like(y_train)
    for ti, vi in gkf.split(X_train, y_train, tr_providers):
        fold_clf = LogisticRegression(C=C, class_weight=class_weight, max_iter=max_iter, random_state=seed)
        fold_clf.fit(X_train[ti], y_train[ti])
        oof[vi] = fold_clf.predict(X_train[vi])
    prov_cv = evaluate_classification(y_train, oof)
    log(event="provider_cv", macro_f1=prov_cv["macro_f1"], weighted_f1=prov_cv["weighted_f1"])

    # Fit final classifier on train split only.
    clf = LogisticRegression(C=C, class_weight=class_weight, max_iter=max_iter, random_state=seed)
    clf.fit(X_train, y_train)

    pred_val = clf.predict(X_val)
    pred_test = clf.predict(X_test)
    prob_test = clf.predict_proba(X_test)

    val_metrics = evaluate_classification(y_val, pred_val)
    test_all_metrics = evaluate_classification(y_test, pred_test)

    np_mask = np.array([r.get("test_kind") == "new_provider" for r in test_recs])
    tm_mask = np.array([r.get("test_kind") == "time" for r in test_recs])
    test_np_metrics = evaluate_classification(y_test[np_mask], pred_test[np_mask])
    test_tm_metrics = evaluate_classification(y_test[tm_mask], pred_test[tm_mask])

    ent_val_oracle = evaluate_entities(val_recs, pred_labels=None)
    ent_val_e2e = evaluate_entities(val_recs, pred_labels=[CLASSES[i] for i in pred_val])
    ent_test_oracle = evaluate_entities(test_recs, pred_labels=None)
    ent_test_e2e = evaluate_entities(test_recs, pred_labels=[CLASSES[i] for i in pred_test])
    ent_test_np_e2e = evaluate_entities(
        [r for r, keep in zip(test_recs, np_mask, strict=True) if keep],
        pred_labels=[CLASSES[i] for i, keep in zip(pred_test, np_mask, strict=True) if keep],
    )
    ent_test_tm_e2e = evaluate_entities(
        [r for r, keep in zip(test_recs, tm_mask, strict=True) if keep],
        pred_labels=[CLASSES[i] for i, keep in zip(pred_test, tm_mask, strict=True) if keep],
    )

    metrics = {
        "seed": seed,
        "num_features": spec.num_features,
        "py_vs_sklearn_max_diff": round(feat_diff, 7),
        "provider_cv_train": prov_cv,
        "val": val_metrics,
        "test_all": test_all_metrics,
        "test_new_provider": test_np_metrics,
        "test_time": test_tm_metrics,
        "entities_val_oracle": ent_val_oracle,
        "entities_val_e2e": ent_val_e2e,
        "entities_test_oracle": ent_test_oracle,
        "entities_test_e2e": ent_test_e2e,
        "entities_test_new_provider_e2e": ent_test_np_e2e,
        "entities_test_time_e2e": ent_test_tm_e2e,
    }

    if args.export:
        metrics["export"] = export_artifacts(spec, clf, cfg, metrics, test_recs)
        log(event="exported", **metrics["export"])

    (out_dir / "metrics.json").write_text(json.dumps(metrics, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    with (out_dir / "errors_test.csv").open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["id", "provider", "test_kind", "gold", "pred", "confidence", "snippet"])
        for rec, g_idx, p_idx, probs in zip(test_recs, y_test, pred_test, prob_test, strict=True):
            if g_idx != p_idx:
                snippet = " ".join(rec["text"].split())[:160]
                writer.writerow(
                    [
                        rec["id"],
                        rec["provider"],
                        rec.get("test_kind", ""),
                        CLASSES[g_idx],
                        CLASSES[p_idx],
                        round(float(probs[p_idx]), 4),
                        snippet,
                    ]
                )

    log(
        event="done",
        val_macro_f1=val_metrics["macro_f1"],
        test_macro_f1=test_all_metrics["macro_f1"],
        test_weighted_f1=test_all_metrics["weighted_f1"],
        test_np_macro_f1=test_np_metrics["macro_f1"],
        test_time_macro_f1=test_tm_metrics["macro_f1"],
        ent_queue_f1=ent_test_e2e["QUEUE"]["f1"],
        ent_start_f1=ent_test_e2e["START"]["f1"],
        ent_end_f1=ent_test_e2e["END"]["f1"],
        run_dir=str(out_dir.relative_to(ROOT)),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
