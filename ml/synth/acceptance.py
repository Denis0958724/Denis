"""T-032: acceptance checks for the pre-generated synthetic sets in data/synth/ (read only, nothing is regenerated
on disk).

1. Reproducibility: the first K samples of the first and the last complete shard of every set are generated again
   in memory with the same seed scheme as synth/make_shards.py and compared with what is stored (exact for LED and
   digits arrays and for table masks; table JPEGs are compared after decoding, max abs difference).
2. Labels: ranges and charset, (total, lit) coverage for LEDs, label length and kind mix for digits, state values
   for table masks, plus an image-vs-label check for tables: on clean tables the cell colour alone (nearest centroid
   per state) must reproduce the state mask.
3. Exact duplicates inside every set (sha1 of the stored sample).
4. Sheets with the label printed under every sample for checking by eye: data/_review/t032/.

Usage (from ml/): .venv/Scripts/python.exe -m synth.acceptance [--k 48]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
SYN = ROOT / "data" / "synth"
OUT = ROOT / "data" / "_review" / "t032"
CHARSET = set("0123456789%.:-")


def complete_shards(d: Path) -> list[Path]:
    return sorted(f for f in d.glob("shard_*.npz") if not f.name.endswith(".tmp.npz"))


def shard_idx(f: Path) -> int:
    return int(f.stem.split("_")[1].split(".")[0])


# ---------- 1. reproducibility ----------

def repro_led(name: str, k: int) -> dict:
    from synth.led import led_sample, letterbox_rgb
    meta = json.loads((SYN / name / "meta.json").read_text(encoding="utf-8"))
    res = {}
    for f in (complete_shards(SYN / name)[0], complete_shards(SYN / name)[-1]):
        z = np.load(f)
        x, y = z["x"], z["y"]
        h, w = x.shape[1:3]
        rng = np.random.default_rng([meta["seed"], shard_idx(f)])
        same_x = same_y = 0
        for i in range(k):
            img, total, lit, vis = led_sample(rng)
            xi = letterbox_rgb(img, h, w)
            same_x += int(np.array_equal(xi, x[i]))
            same_y += int(list(y[i]) == [total, lit, int(vis)])
        res[f.name] = {"k": k, "x_equal": same_x, "y_equal": same_y}
    return res


def repro_digits(name: str, k: int, display_fraction: float = 0.6) -> dict:
    from synth.display import display_sample, letterbox_gray, line_sample
    meta = json.loads((SYN / name / "meta.json").read_text(encoding="utf-8"))
    res = {}
    for f in (complete_shards(SYN / name)[0], complete_shards(SYN / name)[-1]):
        z = np.load(f)
        x, y = z["x"], z["y"]
        h, w = x.shape[1:3]
        rng = np.random.default_rng([meta["seed"], shard_idx(f)])
        same_x = same_y = 0
        max_diff = 0
        for i in range(k):
            img, lab = (display_sample(rng) if rng.random() < display_fraction
                        else line_sample(rng, legacy_fonts=name in LEGACY_FONT_SETS))
            xi = letterbox_gray(img, h, w)
            same_x += int(np.array_equal(xi, x[i]))
            max_diff = max(max_diff, int(np.abs(xi.astype(int) - x[i].astype(int)).max()))
            same_y += int(lab == str(y[i]))
        res[f.name] = {"k": k, "x_equal": same_x, "y_equal": same_y, "x_max_abs_diff": max_diff}
    return res


def repro_tables(name: str, k: int) -> dict:
    from synth.make_shards import letterbox_pair
    from synth.tables import table_sample
    meta = json.loads((SYN / name / "meta.json").read_text(encoding="utf-8"))
    d = SYN / name
    done = sorted(d.glob("shard_*.done"))
    idxs = [int(p.stem.split("_")[1]) for p in (done[0], done[-1])]
    h, w = cv2.imdecode(np.fromfile(str(d / f"{idxs[0]:04d}_0000.jpg"), np.uint8), cv2.IMREAD_COLOR).shape[:2]
    res = {}
    for idx in idxs:
        rng = np.random.default_rng([meta["seed"], idx])
        mask_eq = 0
        img_diff = []
        for i in range(k):
            img, _, masks = table_sample(rng, with_masks=True)
            im, m = letterbox_pair(img, masks, h, w)
            stem = d / f"{idx:04d}_{i:04d}"
            m_disk = cv2.imdecode(np.fromfile(str(stem) + "_m.png", np.uint8), cv2.IMREAD_UNCHANGED)
            mask_eq += int(np.array_equal(m, m_disk))
            enc = cv2.imdecode(cv2.imencode(".jpg", cv2.cvtColor(im, cv2.COLOR_RGB2BGR),
                                            [cv2.IMWRITE_JPEG_QUALITY, 92])[1], cv2.IMREAD_COLOR)
            disk = cv2.imdecode(np.fromfile(str(stem) + ".jpg", np.uint8), cv2.IMREAD_COLOR)
            img_diff.append(int(np.abs(enc.astype(int) - disk.astype(int)).max()))
        res[f"shard_{idx:04d}"] = {"k": k, "mask_equal": mask_eq, "jpg_max_abs_diff": max(img_diff)}
    return res


# ---------- 2-3. labels and duplicates ----------

def stats_led(name: str) -> dict:
    combos, vis, bad, hashes, n = Counter(), Counter(), 0, Counter(), 0
    for f in complete_shards(SYN / name):
        z = np.load(f)
        x, y = z["x"], z["y"]
        for i in range(len(y)):
            t, lit, v = (int(a) for a in y[i])
            n += 1
            if not (2 <= t <= 5 and 0 <= lit <= t and v in (0, 1)):
                bad += 1
            if v == 0 and lit == t:
                bad += 1  # all lit means every position is visible
            combos[(t, lit)] += 1
            vis[v] += 1
            hashes[hashlib.sha1(x[i].tobytes()).hexdigest()] += 1
    missing = [(t, lit) for t in range(2, 6) for lit in range(t + 1) if (t, lit) not in combos]
    return {"n": n, "bad_labels": bad, "missing_total_lit_combos": missing,
            "min_combo": min(combos.values()), "max_combo": max(combos.values()),
            "total_visible_share": round(vis[1] / n, 3),
            "lit0_share": round(sum(c for (t, lit), c in combos.items() if lit == 0) / n, 3),
            "exact_duplicates": sum(c - 1 for c in hashes.values() if c > 1)}


def kind_of(lab: str) -> str:
    if lab.endswith("%"):
        return "percent"
    if ":" in lab:
        return "time"
    if lab.count(".") == 2 and len(lab) == 10:
        return "date"
    if "." in lab:
        return "queue_or_duration"
    if "-" in lab:
        return "hour_range"
    return "number"


def stats_digits(name: str) -> dict:
    lens, kinds, bad, empty, hashes, n = Counter(), Counter(), 0, 0, Counter(), 0
    pct = Counter()
    for f in complete_shards(SYN / name):
        z = np.load(f)
        x, y = z["x"], z["y"]
        for i in range(len(y)):
            lab = str(y[i])
            n += 1
            if not lab:
                empty += 1
            if any(c not in CHARSET for c in lab):
                bad += 1
            lens[len(lab)] += 1
            kinds[kind_of(lab)] += 1
            if lab.endswith("%") and lab[:-1].isdigit():
                v = int(lab[:-1])
                pct["0-9" if v < 10 else ("100" if v == 100 else "10-99")] += 1
                if v > 100:
                    bad += 1
            hashes[hashlib.sha1(x[i].tobytes()).hexdigest()] += 1
    return {"n": n, "bad_charset_or_range": bad, "empty_labels": empty, "max_len": max(lens),
            "len_hist": dict(sorted(lens.items())), "kinds": dict(kinds.most_common()),
            "percent_values": dict(pct), "exact_duplicates": sum(c - 1 for c in hashes.values() if c > 1)}


def stats_tables(name: str, check_n: int = 200) -> dict:
    """State values and an image-vs-label check: per table, nearest colour centroid per state."""
    d = SYN / name
    masks = sorted(d.glob("*_m.png"))
    vals, accs, bad_vals = Counter(), [], 0
    for mp in masks[::max(1, len(masks) // check_n)][:check_n]:
        m = cv2.imdecode(np.fromfile(str(mp), np.uint8), cv2.IMREAD_UNCHANGED)
        im = cv2.imdecode(np.fromfile(str(mp).replace("_m.png", ".jpg"), np.uint8), cv2.IMREAD_COLOR).astype(np.float32)
        st = m[..., 2]
        u = set(np.unique(st).tolist())
        vals.update(u)
        if not u <= {0, 1, 2, 3} or not set(np.unique(m[..., :2]).tolist()) <= {0, 1}:
            bad_vals += 1
        # erode each state region so that rules, text and icons near the borders do not dominate
        cls = [s for s in (1, 2, 3) if (st == s).sum() > 200]
        if len(cls) < 2:
            continue
        pix, lab = [], []
        for s in cls:
            region = cv2.erode((st == s).astype(np.uint8), np.ones((5, 5), np.uint8))
            p = im[region > 0]
            if len(p) > 2000:
                p = p[np.random.default_rng(0).choice(len(p), 2000, replace=False)]
            pix.append(p)
            lab.append(np.full(len(p), s))
        pix, lab = np.concatenate(pix), np.concatenate(lab)
        cents = {s: np.median(pix[lab == s], axis=0) for s in cls}
        pred = np.array(cls)[np.argmin(np.stack([np.linalg.norm(pix - cents[s], axis=1) for s in cls]), axis=0)]
        accs.append(float((pred == lab).mean()))
    accs = np.array(accs)
    return {"tables_checked": len(accs), "mask_state_values": sorted(vals), "bad_mask_values": bad_vals,
            "colour_vs_mask_acc_median": round(float(np.median(accs)), 4),
            "colour_vs_mask_acc_p5": round(float(np.percentile(accs, 5)), 4),
            "tables_below_0.9": int((accs < 0.9).sum())}


# ---------- 4. sheets ----------

def sheet(images: list[np.ndarray], captions: list[str], cols: int, cell: tuple[int, int], out: Path) -> None:
    cw, ch = cell
    rows = (len(images) + cols - 1) // cols
    canvas = Image.new("RGB", (cols * cw, rows * (ch + 16)), (30, 30, 30))
    dr = ImageDraw.Draw(canvas)
    for i, (im, cap) in enumerate(zip(images, captions, strict=True)):
        if im.ndim == 2:
            im = np.stack([im] * 3, axis=2)
        p = Image.fromarray(im).resize((cw - 4, ch - 4))
        x, y = (i % cols) * cw, (i // cols) * (ch + 16)
        canvas.paste(p, (x + 2, y + 2))
        dr.text((x + 3, y + ch), f"{i}: {cap}", fill=(255, 255, 0))
    out.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out)


def make_sheets(n: int = 60) -> None:
    rng = np.random.default_rng(32)
    z = np.load(complete_shards(SYN / "led_v1")[3])
    idx = rng.choice(len(z["y"]), n, replace=False)
    sheet([z["x"][i] for i in idx], [f"t{z['y'][i][0]} l{z['y'][i][1]} v{z['y'][i][2]}" for i in idx],
          6, (200, 80), OUT / "led_sheet.png")
    for name in [d for d in DIGIT_SETS if (SYN / d).exists()]:
        z = np.load(complete_shards(SYN / name)[2])
        idx = rng.choice(len(z["y"]), n, replace=False)
        sheet([z["x"][i] for i in idx], [str(z["y"][i]) for i in idx], 6, (192, 64), OUT / f"{name}_sheet.png")
    d = SYN / "tables_v1"
    files = sorted(d.glob("*_m.png"))
    pick = [files[int(i)] for i in rng.choice(len(files), 6, replace=False)]
    ims, caps = [], []
    for mp in pick:
        m = cv2.imdecode(np.fromfile(str(mp), np.uint8), cv2.IMREAD_UNCHANGED)
        im = cv2.cvtColor(cv2.imdecode(np.fromfile(str(mp).replace("_m.png", ".jpg"), np.uint8), cv2.IMREAD_COLOR),
                          cv2.COLOR_BGR2RGB)
        col = np.zeros_like(im)
        col[m[..., 2] == 1] = (0, 200, 0)
        col[m[..., 2] == 2] = (220, 0, 0)
        col[m[..., 2] == 3] = (230, 200, 0)
        col[(m[..., 0] > 0) | (m[..., 1] > 0)] = (255, 255, 255)
        ims += [im, col]
        caps += [mp.stem[:-2], "mask: green on, red off, yellow maybe"]
    sheet(ims, caps, 2, (576, 384), OUT / "tables_sheet.png")


DIGIT_SETS = ("digits_v1", "digits_v2", "digits_v3")
# digits_v1 and digits_v2 were generated before T-081 changed the font choice for Cyrillic lines: they are replayed
# with line_sample(legacy_fonts=True); newer digit sets use the default.
LEGACY_FONT_SETS = ("digits_v1", "digits_v2")
CURRENT_CODE_SETS = ("led_v1", "digits_v1", "digits_v2", "digits_v3", "tables_v1")


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--k", type=int, default=48)
    ap.add_argument("--skip-stats", action="store_true")
    ap.add_argument("--sets", default=",".join(CURRENT_CODE_SETS),
                    help="sets to regenerate and compare")
    a = ap.parse_args()
    sets = [s for s in a.sets.split(",") if (SYN / s).exists()]
    repro = {}
    for s in sets:
        if s.startswith("led"):
            repro[s] = repro_led(s, a.k)
        elif s.startswith("digits"):
            repro[s] = repro_digits(s, a.k)
        elif s.startswith("tables"):
            repro[s] = repro_tables(s, 3)
    rep = {"repro": repro}
    print(json.dumps(rep["repro"], indent=1), flush=True)
    if not a.skip_stats:
        rep["led_v1"] = stats_led("led_v1")
        print("led_v1", rep["led_v1"], flush=True)
        for name in [d for d in DIGIT_SETS if (SYN / d).exists()]:
            rep[name] = stats_digits(name)
            print(name, rep[name], flush=True)
        rep["tables_v1"] = stats_tables("tables_v1")
        print("tables_v1", rep["tables_v1"], flush=True)
    make_sheets()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "report.json").write_text(json.dumps(rep, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    print(f"wrote {OUT / 'report.json'} and sheets")
    return 0


if __name__ == "__main__":
    sys.exit(main())
