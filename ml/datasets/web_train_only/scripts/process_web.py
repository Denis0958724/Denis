"""T-068: clean the web images of unknown license (data/images/web/) for TRAIN-ONLY use.

Denis's decision (2026-12-03 21:15): images from a regular image search may be used for training only, never in
val/test, never published (git, README, Devpost, video). Everything this script writes stays under data/
(git-ignored): no file names, URLs or page links of this set go into git.

Steps
1. Size check (short side >= 160), EXIF transpose, long side <= 1024, JPEG q90.
2. Faces (YuNet >= 0.7): dropped.
3. Near duplicates by pHash (64 bit): within the web set (<= 6), against D1 train (<= 6) and, stricter, against
   every val/test image of D1 (device_type) and D2 (charge_led, charge_display) (<= 10): the same product photo
   is often on marketplaces and on Commons, and a copy in train would inflate the test metrics.
4. Zero-shot CLIP (open_clip ViT-B-32 laion2b_s34b_b79k, CPU) over our classes plus traps (EV chargers, power
   plants, banners, screenshots, indicator lamps, people): probabilities are stored for the visual review.

Output: data/device_type/processed/web/<class>/<stem>.jpg and data/_meta/web/processed.csv
Usage:  ml/.venv/Scripts/python.exe -I ml/datasets/web_train_only/scripts/process_web.py
"""
from __future__ import annotations

import csv
import json
import sys
from collections import Counter
from pathlib import Path

import imagehash
import numpy as np
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "ml" / "datasets" / "_tools"))
from faces import max_face_score  # noqa: E402

WEB = ROOT / "data" / "images" / "web"
OUT_IMG = ROOT / "data" / "device_type" / "processed" / "web"
META = ROOT / "data" / "_meta" / "web"
CLASS_OF = {"power_station": "power_station", "ups": "ups", "battery_12v": "battery_12v",
            "rechargeable_lamp": "rechargeable_lamp", "powerbank_led": "powerbank", "powerbank_display": "powerbank"}
D2_HINT = {"powerbank_led": "led", "powerbank_display": "display"}
PROMPTS = {
    "powerbank": ["a photo of a power bank", "a photo of a portable phone charger battery pack"],
    "power_station": ["a photo of a portable power station", "a photo of a large portable battery generator with outlets"],
    "laptop": ["a photo of a laptop computer"],
    "smartphone": ["a photo of a smartphone"],
    "tablet": ["a photo of a tablet computer"],
    "router": ["a photo of a wifi router"],
    "ups": ["a photo of an uninterruptible power supply", "a photo of a UPS battery backup unit for a computer"],
    "rechargeable_lamp": ["a photo of a flashlight", "a photo of a camping lantern", "a photo of a rechargeable LED lamp"],
    "battery_12v": ["a photo of a car battery", "a photo of a 12 volt lead acid battery", "a photo of a LiFePO4 battery"],
    "trap_ev_charger": ["a photo of an electric car charging station", "a photo of an EV charger on a wall"],
    "trap_power_plant": ["a photo of a power plant", "a photo of an electrical substation"],
    "trap_text": ["an advertisement banner with text", "a screenshot of a website", "an infographic"],
    "trap_lamp": ["a photo of an indicator lamp on a control panel", "a photo of a light bulb"],
    "trap_person": ["a photo of a person", "a photo of people"],
    "trap_vehicle": ["a photo of a car", "a photo of a truck"],
    "trap_generator": ["a photo of a gasoline generator"],
}
D1_CLASSES = ["powerbank", "power_station", "laptop", "smartphone", "tablet", "router", "ups",
              "rechargeable_lamp", "battery_12v"]


def hamming_min(h: int, arr: np.ndarray) -> int:
    if arr.size == 0:
        return 64
    x = np.bitwise_xor(arr, np.uint64(h))
    bits = np.unpackbits(x.view(np.uint8).reshape(-1, 8), axis=1)
    return int(bits.sum(axis=1).min())


def phash_of_file(p: Path) -> int | None:
    try:
        return int(str(imagehash.phash(ImageOps.exif_transpose(Image.open(p)).convert("RGB"))), 16)
    except Exception:  # noqa: BLE001
        return None


def reference_hashes() -> tuple[np.ndarray, np.ndarray]:
    """pHash of D1 train rows and of all val/test rows of D1 and D2."""
    train, evals = [], []
    d1 = ROOT / "ml" / "datasets" / "device_type" / "manifest.csv"
    with d1.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            ph = next((kv[6:] for kv in r["notes"].split(";") if kv.startswith("phash=")), None)
            h = int(ph, 16) if ph else phash_of_file(ROOT / r["file"])
            if h is None:
                continue
            (train if r["split"] == "train" else evals).append(h)
    for ds in ("charge_led", "charge_display"):
        m = ROOT / "ml" / "datasets" / ds / "manifest.csv"
        if not m.exists():
            continue
        with m.open(encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if r["split"] in ("val", "test"):
                    h = phash_of_file(ROOT / r["file"])
                    if h is not None:
                        evals.append(h)
    return np.array(train, dtype=np.uint64), np.array(evals, dtype=np.uint64)


def clip_scores(paths: list[Path]) -> list[dict]:
    import open_clip
    import torch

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
        out = []
        for i in range(0, len(paths), 32):
            batch = torch.stack([preprocess(Image.open(p).convert("RGB")) for p in paths[i:i + 32]])
            imf = model.encode_image(batch)
            imf = imf / imf.norm(dim=-1, keepdim=True)
            probs = (100.0 * imf @ tf.T).softmax(dim=-1).numpy()
            for row in probs:
                agg: dict[str, float] = {}
                for lab, pr in zip(labels, row):
                    agg[lab] = agg.get(lab, 0.0) + float(pr)
                out.append(agg)
            print(f"clip {min(i + 32, len(paths))}/{len(paths)}", flush=True)
    return out


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    META.mkdir(parents=True, exist_ok=True)
    with (WEB / "manifest.csv").open(encoding="utf-8") as f:
        src = list(csv.DictReader(f))
    ref_train, ref_eval = reference_hashes()
    print(f"reference hashes: train {len(ref_train)}, val/test {len(ref_eval)}")
    kept, drops, web_hashes = [], Counter(), []
    for r in src:
        p = WEB / r["file"]
        cls = CLASS_OF.get(r["class"])
        if cls is None or not p.exists():
            drops["missing_or_unknown_class"] += 1
            continue
        try:
            im = ImageOps.exif_transpose(Image.open(p)).convert("RGB")
        except Exception:  # noqa: BLE001
            drops["unreadable"] += 1
            continue
        if min(im.size) < 160:
            drops["too_small"] += 1
            continue
        im.thumbnail((1024, 1024), Image.LANCZOS)
        if max_face_score(im) >= 0.7:
            drops["face"] += 1
            continue
        h = int(str(imagehash.phash(im)), 16)
        if hamming_min(h, ref_eval) <= 10:
            drops["near_dup_of_val_test"] += 1
            continue
        if hamming_min(h, ref_train) <= 6:
            drops["near_dup_of_d1_train"] += 1
            continue
        if hamming_min(h, np.array(web_hashes, dtype=np.uint64)) <= 6:
            drops["near_dup_within_web"] += 1
            continue
        web_hashes.append(h)
        dst = OUT_IMG / cls / (Path(r["file"]).stem + ".jpg")
        dst.parent.mkdir(parents=True, exist_ok=True)
        im.save(dst, "JPEG", quality=90)
        kept.append({"file": dst.relative_to(ROOT).as_posix(), "class": cls, "web_class": r["class"],
                     "d2_hint": D2_HINT.get(r["class"], ""), "phash": f"{h:016x}", "src_file": r["file"]})
    print("kept:", dict(Counter(k["class"] for k in kept)))
    print("dropped:", dict(drops))
    scores = clip_scores([ROOT / k["file"] for k in kept])
    for k, s in zip(kept, scores):
        d1 = {c: s.get(c, 0.0) for c in D1_CLASSES}
        top = max(s, key=s.get)
        k["clip_top"] = top
        k["clip_p_class"] = round(s.get(k["class"], 0.0), 4)
        k["clip_top_d1"] = max(d1, key=d1.get)
        k["clip_p_trap"] = round(sum(v for lab, v in s.items() if lab.startswith("trap_")), 4)
        k["clip"] = json.dumps({lab: round(v, 3) for lab, v in sorted(s.items(), key=lambda t: -t[1])[:4]})
    cols = ["file", "class", "web_class", "d2_hint", "phash", "clip_top", "clip_top_d1", "clip_p_class", "clip_p_trap",
            "clip", "src_file"]
    with (META / "processed.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, lineterminator="\n")
        w.writeheader()
        w.writerows(kept)
    print(f"wrote {META / 'processed.csv'} ({len(kept)})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
