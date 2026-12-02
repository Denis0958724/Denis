"""Zero-shot CLIP scores for downloaded images (owner: claude-h7w2, T-064).

Model: open_clip ViT-B-32, weights laion2b_s34b_b79k (MIT), from the Hugging Face hub, CPU only (the GPU
is reserved for training under locks/gpu.lock). Scores are a pre-filter for the visual review, never a
final decision: contact sheets are sorted by the score of the class the image was found for, and images
with a very low score are shown on a separate "likely wrong" sheet.

    ml/.venv/Scripts/python.exe -I -X utf8 ml/datasets/scraping/clip_score.py [--source yfcc]
Output: data/_meta/scraping/clip_scores.json  {file: {"p": {label: prob}, "top": label}}
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import META, ROOT, Registry, log  # noqa: E402

OUT = META / "clip_scores.json"
PROMPTS = {
    "powerbank": ["a photo of a power bank", "a photo of a portable phone charger battery pack"],
    "power_station": ["a photo of a portable power station", "a photo of a large portable battery generator with outlets"],
    "laptop": ["a photo of a laptop computer"],
    "smartphone": ["a photo of a smartphone"],
    "tablet": ["a photo of a tablet computer"],
    "router": ["a photo of a wifi router", "a photo of a modem with antennas"],
    "ups": ["a photo of an uninterruptible power supply", "a photo of a UPS battery backup unit"],
    "rechargeable_lamp": ["a photo of a flashlight", "a photo of a camping lantern", "a photo of a rechargeable LED lamp"],
    "battery_12v": ["a photo of a car battery", "a photo of a 12 volt lead acid battery"],
    "led_indicator": ["a close-up photo of small LED battery level indicator lights"],
    "display_percent": ["a close-up photo of a digital display showing battery percentage"],
    "person": ["a photo of a person", "a photo of people"],
    "scene": ["a photo of a building", "a photo of a landscape", "a photo of a street", "a photo of a room"],
    "text": ["a screenshot", "a document with text", "a drawing or diagram"],
    "misc_object": ["a photo of a book", "a photo of a cardboard box", "a photo of a remote control",
                    "a photo of a speaker", "a photo of a computer monitor", "a photo of a desktop computer tower",
                    "a photo of a car", "a photo of food", "a photo of an animal"],
}


def main() -> int:
    import open_clip
    import torch
    from PIL import Image

    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default=None)
    ap.add_argument("--batch", type=int, default=32)
    a = ap.parse_args()

    scores = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    reg = Registry()
    files = [r["file"] for r in reg.ok(a.source) if r["file"] not in scores]
    log(f"to score: {len(files)}")
    if not files:
        return 0
    torch.set_num_threads(4)
    model, _, preprocess = open_clip.create_model_and_transforms("ViT-B-32", pretrained="laion2b_s34b_b79k", device="cpu")
    tok = open_clip.get_tokenizer("ViT-B-32")
    labels, texts = [], []
    for lab, ps in PROMPTS.items():
        for p in ps:
            labels.append(lab)
            texts.append(p)
    with torch.no_grad():
        tf = model.encode_text(tok(texts))
        tf = tf / tf.norm(dim=-1, keepdim=True)
    model.eval()
    for i in range(0, len(files), a.batch):
        chunk = files[i:i + a.batch]
        ims = []
        for f in chunk:
            try:
                ims.append(preprocess(Image.open(ROOT / f).convert("RGB")))
            except OSError:
                ims.append(None)
        ok = [(f, im) for f, im in zip(chunk, ims) if im is not None]
        if not ok:
            continue
        with torch.no_grad():
            imf = model.encode_image(torch.stack([im for _, im in ok]))
            imf = imf / imf.norm(dim=-1, keepdim=True)
            probs = (100.0 * imf @ tf.T).softmax(dim=-1).numpy()
        for (f, _), pr in zip(ok, probs):
            agg: dict[str, float] = {}
            for lab, p in zip(labels, pr):
                agg[lab] = agg.get(lab, 0.0) + float(p)
            scores[f] = {"p": {k: round(v, 4) for k, v in agg.items()}, "top": max(agg, key=agg.get)}
        log(f"{min(i + a.batch, len(files))}/{len(files)}")
        if (i // a.batch) % 10 == 0:
            OUT.write_text(json.dumps(scores), encoding="utf-8")
    OUT.write_text(json.dumps(scores), encoding="utf-8")
    log("done")
    return 0


if __name__ == "__main__":
    sys.exit(main())
