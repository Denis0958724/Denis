"""Extract sharpest frames from Denis's local train-only device videos (T-140 v3).

Reads data/own_photos/2026-12-06_home/labels.csv, takes ONLY rows with split == 'train'
and .mp4 extension (never test photos), picks N evenly spaced sharp frames per clip
(by Laplacian variance inside each bin), saves them under
data/own_photos/2026-12-06_home/frames_train/ and writes manifest_train.csv there.

Everything stays under data/ (git-ignored, never published).
Run from repo root:
    ml/.venv/Scripts/python.exe ml/datasets/device_type/extract_own_video.py
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
OWN_DIR = ROOT / "data" / "own_photos" / "2026-12-06_home"
MANIFEST_FIELDS = [
    "file",
    "source_url",
    "license",
    "author",
    "collected_at",
    "class",
    "annotation_file",
    "split",
    "is_synthetic",
    "notes",
    "group",
]


def sharpness(bgr: np.ndarray) -> float:
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    return float(cv2.Laplacian(gray, cv2.CV_64F).var())


def extract_clip(video_path: Path, out_dir: Path, per_clip: int) -> list[tuple[Path, int, float]]:
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise RuntimeError(f"cannot open {video_path}")
    frames: list[tuple[int, np.ndarray]] = []
    idx = 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        frames.append((idx, frame))
        idx += 1
    cap.release()
    if not frames:
        raise RuntimeError(f"no frames in {video_path}")

    # Skip first/last 5% of frames (often camera pickup / putdown)
    margin = max(1, len(frames) // 20)
    usable = frames[margin : len(frames) - margin] if len(frames) > 2 * margin + per_clip else frames
    edges = np.linspace(0, len(usable), per_clip + 1, dtype=int)

    saved: list[tuple[Path, int, float]] = []
    out_dir.mkdir(parents=True, exist_ok=True)
    for b in range(per_clip):
        lo, hi = int(edges[b]), max(int(edges[b]) + 1, int(edges[b + 1]))
        chunk = usable[lo:hi]
        best_idx, best_img, best_s = -1, None, -1.0
        for fidx, img in chunk:
            s = sharpness(img)
            if s > best_s:
                best_idx, best_img, best_s = fidx, img, s
        assert best_img is not None
        out_path = out_dir / f"{video_path.stem}_f{best_idx:04d}.jpg"
        ok, buf = cv2.imencode(".jpg", best_img, [cv2.IMWRITE_JPEG_QUALITY, 92])
        if not ok:
            raise RuntimeError(f"imencode failed for {out_path}")
        out_path.write_bytes(buf.tobytes())
        saved.append((out_path, best_idx, best_s))
    return saved


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--own-dir", type=Path, default=OWN_DIR)
    ap.add_argument("--per-clip", type=int, default=16)
    a = ap.parse_args()

    labels_csv = a.own_dir / "labels.csv"
    out_dir = a.own_dir / "frames_train"
    manifest_out = a.own_dir / "manifest_train.csv"

    rows_out: list[dict[str, str]] = []
    with labels_csv.open(encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            if row.get("split") != "train":
                continue
            rel = row["file"]
            video_path = a.own_dir / rel
            if video_path.suffix.lower() != ".mp4" or not video_path.exists():
                continue
            cls = row["device_type"]
            device = row.get("device", video_path.stem)
            saved = extract_clip(video_path, out_dir, a.per_clip)
            for out_path, fidx, sharp in saved:
                rows_out.append({
                    "file": out_path.relative_to(ROOT).as_posix(),
                    "source_url": "local://own_photos/2026-12-06_home",
                    "license": "owner-local-train-only",
                    "author": "Denis",
                    "collected_at": "2026-12-06",
                    "class": cls,
                    "annotation_file": "",
                    "split": "train",
                    "is_synthetic": "0",
                    "notes": f"device={device};video={video_path.name};frame={fidx};sharp={sharp:.1f}",
                    "group": f"denis_20261206_{video_path.stem}",
                })
            print(f"{video_path.name} ({cls}): {len(saved)} frames")

    with manifest_out.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=MANIFEST_FIELDS)
        w.writeheader()
        w.writerows(rows_out)
    print(f"wrote {len(rows_out)} train rows to {manifest_out}")


if __name__ == "__main__":
    main()
