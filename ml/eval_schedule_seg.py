"""Model 3 (T-034b): the table segmentation network (SegParser) next to the T-034a baseline on real D3.

Same images, ground truth and metrics as eval_schedule_parser.py (it is reused, not copied), plus
the learned parser in one of several combinations. The combination is chosen on train/val only;
the test split is scored once, at the end, for the chosen mode (no tuning on test).

    cd ml
    .venv/Scripts/python.exe -X utf8 eval_schedule_seg.py --seg models/table_seg.onnx --splits train,val
    .venv/Scripts/python.exe -X utf8 eval_schedule_seg.py --seg runs/table_seg-<run>/best.pt --mode grid-text-seg

Modes (what runs, in order, until one finds a table):
    baseline        grid parser, then the text reader (exactly eval_schedule_parser.py)
    grid-text-seg   grid parser, then the text reader, then the network
    grid-seg-text   grid parser, then the network, then the text reader
    seg-first       the network, then the baseline
    seg-only        the network alone
"""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path

import cv2
import eval_schedule_parser as E
import numpy as np
from common.utils import ML_DIR

MODES = ("baseline", "baseline-seg", "grid-text-seg", "grid-seg-text", "seg-first", "seg-only")


def make_seg(path: str):
    """SegParser over an exported ONNX file or a training checkpoint (best.pt, run on CPU)."""
    from schedparse.segparse import SegParser

    p = Path(path)
    if not p.is_absolute():
        p = ML_DIR / p
    if p.suffix == ".onnx":
        return SegParser(onnx_path=p)
    import torch
    from nets.table_unet import TableUNet

    ck = torch.load(p, map_location="cpu")
    model = TableUNet(tuple(ck["cfg"]["model"]["channels"]))
    model.load_state_dict(ck["model"])
    model.eval()
    return SegParser(torch_model=model, h=ck["cfg"]["input"]["height"], w=ck["cfg"]["input"]["width"])


def parse(img: np.ndarray, mode: str, seg, text_reader):
    from schedparse.parse import parse_image, parse_text_image

    def grid():
        return parse_image(img, text_reader=None)

    def text():
        return parse_text_image(img, text_reader) if text_reader is not None else None

    steps = {
        "baseline": [lambda: parse_image(img, text_reader=text_reader)],
        # what the server runs since T-087 (pipeline.parse_schedule_photo): grid, cards, text, then the net
        "baseline-seg": [lambda: parse_image(img, text_reader=text_reader), lambda: seg(img)],
        "grid-text-seg": [grid, text, lambda: seg(img)],
        "grid-seg-text": [grid, lambda: seg(img), text],
        "seg-first": [lambda: seg(img), lambda: parse_image(img, text_reader=text_reader)],
        "seg-only": [lambda: seg(img)],
    }[mode]
    first = None
    for i, step in enumerate(steps):
        res = step()
        if res is None:
            continue
        first = first or res
        if res.queues:
            res.notes.append(f"step={i}")
            return res
    return first


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seg", default="", help="models/table_seg.onnx or runs/<run>/best.pt")
    ap.add_argument("--mode", default="all", help=f"one of {', '.join(MODES)}, or all (every mode, train/val only)")
    ap.add_argument("--splits", default="train,val", help="comma list of manifest splits to score")
    ap.add_argument("--degrade", default="none", choices=["none", "jpeg60", "half", "photo"])
    ap.add_argument("--no-text", action="store_true")
    ap.add_argument("--text-models", default="", help="models dir for the text reader (default ml/models)")
    ap.add_argument("--text-prefer", default="", help="manifest entry the text reader must use (A/B eval)")
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    modes = list(MODES) if a.mode == "all" else [a.mode]
    if a.mode == "all" and "test" in a.splits.split(","):
        raise SystemExit("--mode all is for choosing a mode on train/val; score test with one --mode")
    seg = make_seg(a.seg) if a.seg else None
    if seg is None:
        modes = ["baseline"]
    text_reader = None if a.no_text else E.make_digits_reader(
        models_dir=Path(a.text_models) if a.text_models else None, prefer=a.text_prefer or None)
    want = set(a.splits.split(","))
    skip = E.excluded_files()
    ann_map = E.manifest_annotation_map()
    splits = E.manifest_splits()
    images = []
    for side_path in sorted(E.RAW.glob("*/*.json")):
        side = json.loads(side_path.read_text(encoding="utf-8"))
        img_path = side_path.with_name(side.get("file_name", side_path.stem + ".png"))
        if not img_path.exists() or img_path.name in skip or splits.get(img_path.name, "unknown") not in want:
            continue
        gt, _ = E.load_gt(img_path, side, ann_map)
        if gt is not None:
            images.append((side_path.parent.name, splits[img_path.name], img_path, gt))
    print(f"images {len(images)} in splits {sorted(want)}; modes {modes}")
    rng = np.random.default_rng(0)
    report: dict = {"splits": sorted(want), "degrade": a.degrade, "seg": a.seg, "modes": {}}
    for mode in modes:
        agg = defaultdict(lambda: [0, 0, 0, 0, 0, 0])  # images, found, cells_ok, cells, queues_ok, queues
        for prov, split, img_path, gt in images:
            img = cv2.cvtColor(cv2.imdecode(np.fromfile(str(img_path), np.uint8), cv2.IMREAD_COLOR), cv2.COLOR_BGR2RGB)
            img = E.degrade(img, a.degrade, rng)
            res = parse(img, mode, seg, text_reader)
            for key in ("ALL", f"split:{split}", f"{prov}:{split}"):
                t = agg[key]
                t[0] += 1
                t[1] += int(bool(res.queues))
                for q, truth in gt.items():
                    pred = res.queues.get(q)
                    t[5] += 1
                    t[3] += len(truth)
                    if pred is None:
                        continue
                    ok = sum(x == y for x, y in zip(pred, truth, strict=True))
                    t[2] += ok
                    t[4] += int(ok == len(truth))
        report["modes"][mode] = {}
        for key in sorted(agg, key=lambda k: (k != "ALL", k)):
            t = agg[key]
            m = {"images": t[0], "found": round(t[1] / t[0], 3), "cell_acc": round(t[2] / max(1, t[3]), 4),
                 "queue_exact": round(t[4] / max(1, t[5]), 4)}
            report["modes"][mode][key] = m
            print(f"{mode:14s} {key:34s} images={m['images']:3d} found={m['found']:.3f} "
                  f"cell_acc={m['cell_acc']:.4f} queue_exact={m['queue_exact']:.4f}")
    if a.out:
        Path(a.out).write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
