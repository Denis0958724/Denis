"""Blender frames (render_charge.py) -> shards in the led_v1 / digits format, a measurement of the
shipped model 2 on them, and contact sheets for a visual check (T-084).

Crops are made exactly like the real-photo evaluations of model 2: the LED strip box is widened to
the 3:1 guide frame with a 1.3 margin (train_charge_led.crop_strip), the display box gets a 10 %
margin (eval_charge_reader.evaluate_digits_real). So "shipped model on Blender crops" is measured
the same way as "shipped model on real photos".

    cd ml
    .venv/Scripts/python.exe -X utf8 -m synth.blender.to_shards --frames ../data/synth/blender_v1/frames
"""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path

import cv2
import numpy as np
import onnxruntime as ort
import torch
from common.utils import ROOT
from nets.crnn import CHARSET
from nets.led_counter import TOTAL_MIN
from train_charge_led import crop_strip, to_input
from train_digits import lev

from synth.display import letterbox_gray
from synth.led import letterbox_rgb

MODELS = ROOT / "ml" / "models"


def load_frames(frames: Path) -> list[dict]:
    rows = []
    for f in sorted(frames.glob("labels_*.jsonl")):
        rows += [json.loads(line) for line in f.read_text(encoding="utf-8").splitlines() if line.strip()]
    rows.sort(key=lambda r: r["index"])
    return [r for r in rows if (frames / r["file"]).exists()]


def read_rgb(path: Path) -> np.ndarray:
    return cv2.cvtColor(cv2.imdecode(np.fromfile(str(path), np.uint8), cv2.IMREAD_COLOR), cv2.COLOR_BGR2RGB)


def display_crop(img: np.ndarray, bbox) -> np.ndarray:
    x, y, w, h = bbox
    mx, my = int(w * 0.1), int(h * 0.1)
    return img[max(0, y - my) : y + h + my, max(0, x - mx) : x + w + mx]


def session(name: str) -> ort.InferenceSession:
    man = json.loads((MODELS / "manifest.json").read_text(encoding="utf-8"))
    entry = next(m for m in man["models"] if m["name"] == name)
    # Unfused QDQ, as on the server (T-138): synthetic labels must not depend on the CPU (T-142).
    so = ort.SessionOptions()
    so.add_session_config_entry("session.disable_quant_qdq", "1")
    return ort.InferenceSession((MODELS / entry["file"]).read_bytes(), so, providers=["CPUExecutionProvider"])


def ctc(lp: np.ndarray) -> str:
    out, prev = [], 0
    for i in lp.argmax(-1):
        if i != 0 and i != prev:
            out.append(CHARSET[int(i) - 1])
        prev = int(i)
    return "".join(out)


def sheet(images: list[np.ndarray], captions: list[str], path: Path, cols: int = 6) -> None:
    tiles = []
    for im, cap in zip(images, captions, strict=True):
        t = cv2.cvtColor(im, cv2.COLOR_GRAY2BGR) if im.ndim == 2 else cv2.cvtColor(im, cv2.COLOR_RGB2BGR)
        t = cv2.resize(t, (240, int(240 * t.shape[0] / t.shape[1])))
        t = cv2.copyMakeBorder(t, 18, 2, 2, 2, cv2.BORDER_CONSTANT, value=(255, 255, 255))
        cv2.putText(t, cap, (3, 13), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 0, 0), 1)
        tiles.append(t)
    if not tiles:
        return
    h = max(t.shape[0] for t in tiles)
    tiles = [cv2.copyMakeBorder(t, 0, h - t.shape[0], 0, 0, cv2.BORDER_CONSTANT, value=(255, 255, 255)) for t in tiles]
    while len(tiles) % cols:
        tiles.append(np.full_like(tiles[0], 255))
    rows = [np.concatenate(tiles[i : i + cols], 1) for i in range(0, len(tiles), cols)]
    # cv2.imwrite fails silently on non-ASCII Windows paths (this repo lives under Cyrillic folders).
    ok, buf = cv2.imencode(".jpg", np.concatenate(rows, 0))
    if not ok:
        raise RuntimeError(f"could not encode the review sheet {path}")
    buf.tofile(str(path))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames", default=str(ROOT / "data" / "synth" / "blender_v1" / "frames"))
    ap.add_argument("--out", default=str(ROOT / "data" / "synth" / "blender_v1"))
    a = ap.parse_args()
    frames, out = Path(a.frames), Path(a.out)
    rows = load_frames(frames)
    led_sess, dig_sess = session("charge_led"), session("digits")
    led_x, led_y, dig_x, dig_y = [], [], [], []
    per = defaultdict(lambda: {"n": 0, "ok": 0, "within1": 0, "total_ok": 0, "vis_n": 0, "vis_ok": 0,
                               "chars": 0, "char_edits": 0})
    led_review, dig_review = [], []
    skipped = 0
    for r in rows:
        bbox = r.get("strip_bbox") or r.get("display_bbox")
        if not bbox:
            skipped += 1  # the indicator left the frame: no honest label for it
            continue
        img = read_rgb(frames / r["file"])
        if r["kind"] == "led":
            x = letterbox_rgb(crop_strip(img, bbox), 80, 240)
            led_x.append(x)
            led_y.append((r["n_segments"], r["n_lit"], r["total_visible"]))
            p = led_sess.run(None, {led_sess.get_inputs()[0].name: to_input(torch.from_numpy(x[None])).numpy()})[0][0]
            lit, tot = int(np.argmax(p[:6])), int(np.argmax(p[6:10])) + TOTAL_MIN
            for key in ("led", f"led:{r['lighting']}"):
                s = per[key]
                s["n"] += 1
                s["ok"] += int(lit == r["n_lit"])
                s["within1"] += int(abs(lit - r["n_lit"]) <= 1)
                s["total_ok"] += int(tot == r["n_segments"])
                if r["total_visible"]:  # the total only counts where the picture shows it
                    s["vis_n"] += 1
                    s["vis_ok"] += int(tot == r["n_segments"])
            if len(led_review) < 36:
                cap = f"{r['index']} gt {r['n_lit']}/{r['n_segments']} pred {lit}/{tot} {r['lighting']}"
                led_review.append((x, cap))
        else:
            g = letterbox_gray(display_crop(img, bbox), 64, 192)
            dig_x.append(g)
            dig_y.append(r["text"])
            xin = ((g.astype(np.float32) / 255.0 - 0.5) / 0.5)[None, None]
            pred = ctc(dig_sess.run(None, {dig_sess.get_inputs()[0].name: xin})[0][0])
            for key in ("display", f"display:{r['lighting']}", f"display:{r['display_type']}"):
                s = per[key]
                s["n"] += 1
                s["ok"] += int(pred == r["text"])
                s["chars"] += len(r["text"])
                s["char_edits"] += lev(pred, r["text"])
            if len(dig_review) < 36:
                dig_review.append((g, f"{r['index']} gt {r['text']} pred {pred} {r['lighting']}"))

    for sub, x, y, kind in (("led", led_x, led_y, "led"), ("digits", dig_x, dig_y, "digits")):
        d = out / sub
        d.mkdir(parents=True, exist_ok=True)
        yy = np.array(y, dtype=np.int16) if kind == "led" else np.array(y)
        np.savez_compressed(d / "shard_0000.npz", x=np.stack(x), y=yy)
        meta = {"kind": kind, "source": "blender", "shards": 1, "per_shard": len(x), "frames": str(frames.name),
                "seed": rows[0]["seed"] if rows else None, "blender": rows[0]["blender"] if rows else None,
                "generator": "ml/synth/blender/render_charge.py + to_shards.py (crops as in the real-photo evals)"}
        (d / "meta.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")

    report = {"frames": len(rows), "skipped_no_bbox": skipped, "led": len(led_x), "display": len(dig_x),
              "shipped_model": {}}
    for key, s in sorted(per.items()):
        if key.startswith("led"):
            report["shipped_model"][key] = {"n": s["n"], "lit_acc": round(s["ok"] / s["n"], 4),
                                            "lit_within_1": round(s["within1"] / s["n"], 4),
                                            "total_acc": round(s["total_ok"] / s["n"], 4),
                                            "total_visible_n": s["vis_n"],
                                            "total_acc_visible": round(s["vis_ok"] / max(1, s["vis_n"]), 4)}
        else:
            report["shipped_model"][key] = {"n": s["n"], "exact": round(s["ok"] / s["n"], 4),
                                            "char_acc": round(1 - s["char_edits"] / max(1, s["chars"]), 4)}
    (out / "report.json").write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    sheet([im for im, _ in led_review], [c for _, c in led_review], out / "review_led.jpg")
    sheet([im for im, _ in dig_review], [c for _, c in dig_review], out / "review_digits.jpg")
    print(json.dumps(report, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
