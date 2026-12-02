"""Annotation helpers for agents that label by looking at images.

grid  : draw a labelled coordinate grid over an image so a reviewer can read off pixel boxes.
check : draw a proposed box (and optional segment boxes) to verify an annotation, plus a zoomed crop.

Usage (from project root):
    ml/.venv/Scripts/python.exe -I ml/datasets/_tools/grid_overlay.py grid  <image> <out.jpg> [--step 50]
    ml/.venv/Scripts/python.exe -I ml/datasets/_tools/grid_overlay.py check <image> <out.jpg> --box x,y,w,h [--seg x,y,w,h ...]

Coordinates are pixels of the ORIGINAL image (after EXIF transpose), x,y = top-left corner.
The output is scaled to at most 1024 px for viewing, labels always show original pixel values.
"""
import argparse
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps


def font(size: int):
    try:
        return ImageFont.truetype("arial.ttf", size)
    except OSError:
        return ImageFont.load_default()


def load(path: str) -> Image.Image:
    return ImageOps.exif_transpose(Image.open(path)).convert("RGB")


def cmd_grid(a) -> int:
    im = load(a.image)
    W, H = im.size
    scale = min(1.0, 1024 / max(W, H))
    view = im.resize((round(W * scale), round(H * scale))) if scale < 1 else im.copy()
    d = ImageDraw.Draw(view)
    f = font(12)
    step = a.step or max(20, round(max(W, H) / 20 / 10) * 10)
    for x in range(0, W, step):
        vx = round(x * scale)
        major = (x // step) % 2 == 0
        d.line([(vx, 0), (vx, view.height)], fill=(255, 0, 255) if major else (0, 200, 255), width=1)
        if major:
            d.text((vx + 2, 2), str(x), fill=(255, 255, 0), font=f, stroke_width=2, stroke_fill=(0, 0, 0))
    for y in range(0, H, step):
        vy = round(y * scale)
        major = (y // step) % 2 == 0
        d.line([(0, vy), (view.width, vy)], fill=(255, 0, 255) if major else (0, 200, 255), width=1)
        if major:
            d.text((2, vy + 2), str(y), fill=(255, 255, 0), font=f, stroke_width=2, stroke_fill=(0, 0, 0))
    d.text((view.width - 170, view.height - 18), f"{W}x{H} step {step}", fill=(255, 255, 0), font=f,
           stroke_width=2, stroke_fill=(0, 0, 0))
    view.save(a.out, "JPEG", quality=90)
    print(f"{W}x{H} step={step} -> {a.out}")
    return 0


def parse_box(s: str):
    x, y, w, h = (int(round(float(v))) for v in s.split(","))
    return x, y, w, h


def cmd_check(a) -> int:
    im = load(a.image)
    W, H = im.size
    x, y, w, h = parse_box(a.box)
    segs = [parse_box(s) for s in (a.seg or [])]
    full = im.copy()
    d = ImageDraw.Draw(full)
    lw = max(2, round(max(W, H) / 400))
    d.rectangle([x, y, x + w, y + h], outline=(255, 0, 255), width=lw)
    for sx, sy, sw, sh in segs:
        d.rectangle([sx, sy, sx + sw, sy + sh], outline=(0, 255, 0), width=max(1, lw // 2))
    scale = min(1.0, 700 / max(W, H))
    full = full.resize((round(W * scale), round(H * scale)))
    pad_w, pad_h = max(10, w // 2), max(10, h // 2)
    cx0, cy0 = max(0, x - pad_w), max(0, y - pad_h)
    cx1, cy1 = min(W, x + w + pad_w), min(H, y + h + pad_h)
    crop = im.crop((cx0, cy0, cx1, cy1))
    cd = ImageDraw.Draw(crop)
    cd.rectangle([x - cx0, y - cy0, x - cx0 + w, y - cy0 + h], outline=(255, 0, 255), width=2)
    for sx, sy, sw, sh in segs:
        cd.rectangle([sx - cx0, sy - cy0, sx - cx0 + sw, sy - cy0 + sh], outline=(0, 255, 0), width=1)
    cs = min(4.0, 600 / max(crop.size))
    crop = crop.resize((max(1, round(crop.width * cs)), max(1, round(crop.height * cs))), Image.NEAREST)
    out = Image.new("RGB", (full.width + crop.width + 10, max(full.height, crop.height)), (30, 30, 30))
    out.paste(full, (0, 0))
    out.paste(crop, (full.width + 10, 0))
    out.save(a.out, "JPEG", quality=90)
    print(f"box {x},{y},{w},{h} segs={len(segs)} -> {a.out}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("grid")
    g.add_argument("image")
    g.add_argument("out")
    g.add_argument("--step", type=int, default=0)
    c = sub.add_parser("check")
    c.add_argument("image")
    c.add_argument("out")
    c.add_argument("--box", required=True)
    c.add_argument("--seg", action="append")
    a = ap.parse_args()
    return cmd_grid(a) if a.cmd == "grid" else cmd_check(a)


if __name__ == "__main__":
    sys.exit(main())
