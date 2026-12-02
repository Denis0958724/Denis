"""Manual D2 annotation by the image-hunter (owner: claude-h7w2, T-064).

1) Look at the image with a coordinate grid (pixel labels every 100 px of the original image):
    ml/.venv/Scripts/python.exe -I -X utf8 ml/datasets/scraping/annotate_d2.py grid data/charge_candidates/yfcc/led_indicator/yfcc_1.jpg
   -> data/_review/grid_<stem>.jpg
2) Write the annotation (JSON of ml/DATA_CONTRACT.md D2a or D2b) and a manifest row:
    ... annotate_d2.py led  FILE --box x,y,w,h --segments 4 --lit 3 --layout dots --color blue --device powerbank
    ... annotate_d2.py disp FILE --box x,y,w,h --text 85 --percent-sign --type seven_segment --device power_station
    ... annotate_d2.py led  FILE --unknown "lit count not readable"     (kept out of the test split)
   Annotations: ml/datasets/charge_led/annotations/hunter/<stem>.json, ml/datasets/charge_display/annotations/hunter/<stem>.json
   Manifests:   ml/datasets/charge_led/manifest_hunter.csv, ml/datasets/charge_display/manifest_hunter.csv
   Source, license, author and group of the file come from the downloads registry.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import DATA, ROOT, Registry, now_kyiv, split_for_group  # noqa: E402

FIELDS = ["file", "source_url", "license", "author", "collected_at", "class", "annotation_file", "split",
          "is_synthetic", "notes", "group"]
DS = {"led": "charge_led", "disp": "charge_display"}
REVIEWER = "claude-h7w2"


def grid(file: str) -> Path:
    from PIL import Image, ImageDraw, ImageFont

    im = Image.open(ROOT / file).convert("RGB")
    W, H = im.size
    scale = min(1.0, 1400 / max(W, H))
    view = im.resize((round(W * scale), round(H * scale)))
    d = ImageDraw.Draw(view)
    try:
        font = ImageFont.truetype("arial.ttf", 14)
    except OSError:
        font = ImageFont.load_default()
    step = 50
    for x in range(0, W, step):
        X = round(x * scale)
        d.line([(X, 0), (X, view.size[1])], fill=(255, 0, 0) if x % 100 == 0 else (0, 120, 255), width=1)
        if x % 100 == 0:
            d.text((X + 2, 2), str(x), fill=(255, 255, 0), font=font)
    for y in range(0, H, step):
        Y = round(y * scale)
        d.line([(0, Y), (view.size[0], Y)], fill=(255, 0, 0) if y % 100 == 0 else (0, 120, 255), width=1)
        if y % 100 == 0:
            d.text((2, Y + 2), str(y), fill=(255, 255, 0), font=font)
    out = DATA / "_review" / f"grid_{Path(file).stem}.jpg"
    out.parent.mkdir(parents=True, exist_ok=True)
    view.save(out, quality=90)
    print(out.relative_to(ROOT).as_posix(), f"original {W}x{H}")
    return out


def write(kind: str, a) -> None:
    reg = Registry()
    rec = next((r for r in reg.rows.values() if r.get("ok") and r["file"] == a.file), None)
    if rec is None:
        sys.exit(f"{a.file} is not in the downloads registry")
    stem = Path(a.file).stem
    ds = DS[kind]
    ann_dir = ROOT / "ml" / "datasets" / ds / "annotations" / "hunter"
    ann_dir.mkdir(parents=True, exist_ok=True)
    box = [int(v) for v in a.box.split(",")] if a.box else None
    if kind == "led":
        ann = {"strip_bbox": box, "n_segments": a.segments, "n_lit": a.lit, "blinking": False,
               "layout": a.layout, "led_color": a.color, "device_class": a.device}
        cls = "led_indicator"
    else:
        ann = {"display_bbox": box, "text": a.text, "has_percent_sign": a.percent_sign, "display_type": a.type,
               "device_class": a.device}
        cls = "display_percent"
    if a.unknown:
        ann["label_status"] = "unknown"
        ann["unknown_reason"] = a.unknown
    else:
        ann["label_status"] = "manual"
    ann["annotator"] = REVIEWER
    ann["annotated_at"] = now_kyiv()
    ann_p = ann_dir / f"{stem}.json"
    ann_p.write_text(json.dumps(ann, ensure_ascii=False, indent=1), encoding="utf-8")
    man = ROOT / "ml" / "datasets" / ds / "manifest_hunter.csv"
    rows = []
    if man.exists():
        with man.open(encoding="utf-8", newline="") as f:
            rows = [r for r in csv.DictReader(f) if r["file"] != a.file]
    split = split_for_group(rec["group"])
    notes = f"src={rec['source']};img={rec.get('image_url', '')};sha256={rec['sha256']};label_status={ann['label_status']};annotator={REVIEWER}"
    if a.unknown and split == "test":
        split = "train"
        notes += ";moved_from_test=unknown label"
    rows.append({"file": a.file, "source_url": rec.get("landing_url", ""), "license": rec["license_code"],
                 "author": rec.get("author", ""), "collected_at": rec["at"], "class": cls,
                 "annotation_file": ann_p.relative_to(ROOT).as_posix(), "split": split, "is_synthetic": "0",
                 "notes": notes, "group": rec["group"]})
    with man.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, lineterminator="\n")
        w.writeheader()
        w.writerows(sorted(rows, key=lambda r: r["file"]))
    print(f"{ann_p.relative_to(ROOT).as_posix()} ({ann['label_status']}), split {split}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["grid", "led", "disp"])
    ap.add_argument("file")
    ap.add_argument("--box")
    ap.add_argument("--segments", type=int)
    ap.add_argument("--lit", type=int)
    ap.add_argument("--layout", default="dots", choices=["dots", "bars", "ring", "digits"])
    ap.add_argument("--color", default="blue", choices=["blue", "white", "green", "red", "other"])
    ap.add_argument("--device", default="powerbank")
    ap.add_argument("--text")
    ap.add_argument("--percent-sign", action="store_true")
    ap.add_argument("--type", default="seven_segment", choices=["seven_segment", "lcd_dot", "oled", "other"])
    ap.add_argument("--unknown", default="")
    a = ap.parse_args()
    if a.cmd == "grid":
        grid(a.file)
    else:
        write(a.cmd, a)
    return 0


if __name__ == "__main__":
    sys.exit(main())
