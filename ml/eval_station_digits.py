"""T-083: how a digit reader (ONNX, digits format) copes with power-station panels. Measurement only.

Reads:
  - data/synth/digits_station_val_v1 (synthetic station panels, synth/make_station_set.py) and fresh ordinary
    synthetic displays (display_sample, fixed seed) for comparison;
  - the real Bluetti AC50B 81 % photo of D2b test (own-denis): crop by its display_bbox annotation and the wider crop
    from the T-033 review. Nothing is tuned on it.
Lives outside ml/synth on purpose: the generators there must never read image files (acceptance check).

Usage (from ml/):
    .venv/Scripts/python.exe eval_station_digits.py [--onnx models/digits.onnx] [--n 400] [--out path.json]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ML = Path(__file__).resolve().parent
ROOT = ML.parent
sys.path.insert(0, str(ML))

from synth.display import CHARSET, display_sample, letterbox_gray  # noqa: E402

BLUETTI_ANN = ROOT / "ml/datasets/charge_display/annotations/own_2026-12-03_home__station_bluetti-ac50b_81_01.json"
BLUETTI_ORIG = ROOT / "data/own_photos/2026-12-03_home/station_bluetti-ac50b_81_01.jpg"


def session(path: Path):
    import onnxruntime as ort
    # Unfused QDQ, as on the server (T-138): the measured numbers must not depend on the CPU (T-142).
    so = ort.SessionOptions()
    so.log_severity_level = 3
    so.add_session_config_entry("session.disable_quant_qdq", "1")
    return ort.InferenceSession(path.read_bytes(), so, providers=["CPUExecutionProvider"])


def decode(lp: np.ndarray) -> tuple[str, float]:
    """CTC greedy; confidence = min max-prob over emitted chars (as in ml/models/manifest.json)."""
    best, p = lp.argmax(axis=1), np.exp(lp.max(axis=1))
    text, conf, prev = [], 1.0, 0
    for k, b in zip(best, p, strict=True):
        if k != 0 and k != prev:
            text.append(CHARSET[k - 1])
            conf = min(conf, float(b))
        prev = k
    return "".join(text), (conf if text else 0.0)


def read_gray(sess, grays: np.ndarray) -> list[tuple[str, float]]:
    """grays: (N, 64, 192) uint8, already letterboxed."""
    out = []
    for i in range(0, len(grays), 64):
        x = ((grays[i:i + 64].astype(np.float32) / 255.0 - 0.5) / 0.5)[:, None]
        for b in range(len(x)):  # the exported model has batch 1
            out.append(decode(sess.run(None, {"image": x[b:b + 1]})[0][0]))
    return out


def score(pred: list[tuple[str, float]], labels: list[str]) -> dict:
    num_ok = [pt.rstrip("%") == lab.rstrip("%") for (pt, _), lab in zip(pred, labels, strict=True)]
    seq_ok = [pt == lab for (pt, _), lab in zip(pred, labels, strict=True)]
    wrong_hi = [(lab, pt, round(c, 3)) for (pt, c), lab, o in zip(pred, labels, num_ok, strict=True)
                if not o and c >= 0.95]
    # the app autosaves a display reading only with confidence >= 0.95 and a percent >= 10 (D-017)
    def pct(s):
        s = s.rstrip("%")
        return int(s) if s.isdigit() else -1
    unsafe = sum(1 for (pt, c), lab, o in zip(pred, labels, num_ok, strict=True)
                 if not o and c >= 0.95 and pct(pt) >= 10)
    return {"n": len(labels), "number_acc": round(float(np.mean(num_ok)), 4),
            "seq_acc": round(float(np.mean(seq_ok)), 4), "wrong_conf_ge_0.95": len(wrong_hi),
            "unsafe_autosaves": unsafe, "examples_wrong_confident": wrong_hi[:6]}


def bluetti_crops() -> list[tuple[str, np.ndarray]]:
    ann = json.loads(BLUETTI_ANN.read_text(encoding="utf-8"))
    im = np.asarray(Image.open(ROOT / ann["source_image"]).convert("RGB"))
    x, y, w, h = ann["display_bbox"]
    m = 0.1
    crops = [("display_bbox+10%", im[max(0, int(y - m * h)):int(y + h * (1 + m)),
                                     max(0, int(x - m * w)):int(x + w * (1 + m))])]
    if BLUETTI_ORIG.exists():
        o = np.asarray(Image.open(BLUETTI_ORIG).convert("RGB"))
        crops.append(("review wide crop [950,570,1370,900]", o[570:900, 950:1370]))
    return crops


def real_d2b(sess) -> dict:
    """D2b test crops (display_bbox + 10 %, as eval_charge_reader.evaluate_digits_real): one-line displays, full
    multi-line monitor screens (wrong framing) and their top-line crops; with confident errors and unsafe autosaves."""
    import csv

    groups: dict[str, tuple[list, list]] = {"single_line": ([], []), "multiline_full": ([], []), "top_line": ([], [])}
    with (ROOT / "ml/datasets/charge_display/manifest.csv").open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row.get("split") != "test" or row.get("is_synthetic") == "1":
                continue
            ann = json.loads((ROOT / row["annotation_file"]).read_text(encoding="utf-8"))
            im = np.asarray(Image.open(ROOT / row["file"]).convert("RGB"))
            x, y, w, h = ann["display_bbox"]
            mx, my = int(w * 0.1), int(h * 0.1)
            crop = im[max(0, y - my):y + h + my, max(0, x - mx):x + w + mx]
            gt = ann["text"] + ("%" if ann.get("has_percent_sign") else "")
            if ann.get("lines") and len(ann["lines"]) > 1:
                groups["multiline_full"][0].append(letterbox_gray(crop, 64, 192))
                groups["multiline_full"][1].append(gt)
                groups["top_line"][0].append(letterbox_gray(crop[:max(16, int(crop.shape[0] * 0.4)), :], 64, 192))
                groups["top_line"][1].append(gt)
            else:
                groups["single_line"][0].append(letterbox_gray(crop, 64, 192))
                groups["single_line"][1].append(gt)
    out = {}
    for k, (xs, ys) in groups.items():
        if xs:
            pred = read_gray(sess, np.stack(xs))
            out[k] = score(pred, ys)
            if k == "single_line":
                out[k]["details"] = [(g, p, round(c, 3)) for (p, c), g in zip(pred, ys, strict=True)]
    return out


def evaluate(onnx: Path, n: int, offset: int = 2500) -> dict:
    """offset: the station samples before it select checkpoints in train_digits_station.py; report after it."""
    sess = session(onnx)
    res = {"model": str(onnx.relative_to(ROOT)) if onnx.is_relative_to(ROOT) else str(onnx)}
    z = np.load(ROOT / "data" / "synth" / "digits_station_val_v1" / "shard_0000.npz")
    xs, ys = z["x"][offset:offset + n], [str(v) for v in z["y"][offset:offset + n]]
    res["station_heldout"] = score(read_gray(sess, xs), ys)
    rng = np.random.default_rng(8301)
    imgs, labs = [], []
    for _ in range(n):
        img, lab = display_sample(rng)
        imgs.append(letterbox_gray(img, 64, 192))
        labs.append(lab)
    res["ordinary_synth"] = score(read_gray(sess, np.stack(imgs)), labs)
    res["real_bluetti_81"] = {nm: read_gray(sess, letterbox_gray(c, 64, 192)[None])[0] for nm, c in bluetti_crops()}
    res["real_d2b_test"] = real_d2b(sess)
    return res


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--onnx", default=str(ML / "models" / "digits.onnx"))
    ap.add_argument("--n", type=int, default=400)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    res = evaluate(Path(a.onnx).resolve(), a.n)
    txt = json.dumps(res, indent=1, ensure_ascii=False)
    print(txt)
    if a.out:
        Path(a.out).write_text(txt, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
