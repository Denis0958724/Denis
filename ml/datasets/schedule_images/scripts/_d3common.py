"""Shared helpers for the D3 schedule-image set (stdlib only).

- store_image(): saves data/schedule_images/raw/<provider>/<provider>_<YYYYMMDD>_<n>.<ext> plus a sidecar
  <same stem>.json (source_url, fetched_at, published_at, page_url, sha256, width, height, ...).
  Exact duplicates (sha256) and already stored source URLs are skipped, so every fetch script is resumable.
- make_label() / write_label(): D3 label JSON (ml/DATA_CONTRACT.md, section D3) with "region" and
  "label_source" added; cells start at 00:00 Kyiv time.
- image_size(): width/height from PNG/JPEG/GIF/WebP headers.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _polite import ROOT, now_kyiv  # noqa: E402

MAIN_RAW = ROOT / "data" / "schedule_images" / "raw"


def _env_dir(name: str, default: Path) -> Path:
    """D3_RAW / D3_ANN switch the image and label folders (T-096: a separate fresh holdout set); relative paths
    are taken from the project root. Unset: the main D3 folders."""
    v = os.environ.get(name)
    if not v:
        return default
    p = Path(v)
    return p if p.is_absolute() else ROOT / p


RAW = _env_dir("D3_RAW", MAIN_RAW)
ANN = _env_dir("D3_ANN", ROOT / "ml" / "datasets" / "schedule_images" / "annotations")
STD_QUEUES = ["1.1", "1.2", "2.1", "2.2", "3.1", "3.2", "4.1", "4.2", "5.1", "5.2", "6.1", "6.2"]

# provider id -> (region id from server/regions.py, utility name for the manifest "author" column)
PROVIDERS = {
    "volynoblenergo": ("volyn", "PrAT Volynoblenergo"),
    "khmelnytskoblenergo": ("khmelnytskyi", "AT Khmelnytskoblenergo"),
    "sumyoblenergo": ("sumy", "AT Sumyoblenergo"),
    "zakarpattiaoblenergo": ("zakarpattia", "PrAT Zakarpattiaoblenergo"),
    "chernihivoblenergo": ("chernihiv", "AT Chernihivoblenergo"),
    "loe-lviv": ("lviv", "PrAT Lvivoblenergo"),
    "dtek-kyiv": ("kyiv-city", "DTEK Kyiv Electric Networks"),
    "dtek-kyiv-oblast": ("kyiv-oblast", "DTEK Kyiv Regional Electric Networks"),
    "dtek-dnipropetrovsk": ("dnipropetrovsk", "DTEK Dnipro Electric Networks"),
    "dtek-odesa": ("odesa", "DTEK Odesa Electric Networks"),
}


def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def image_size(b: bytes) -> tuple[int | None, int | None, str]:
    """Return (width, height, ext) from the file header; (None, None, '') if unknown."""
    if b[:8] == b"\x89PNG\r\n\x1a\n" and len(b) >= 24:
        w, h = struct.unpack(">II", b[16:24])
        return w, h, "png"
    if b[:6] in (b"GIF87a", b"GIF89a"):
        w, h = struct.unpack("<HH", b[6:10])
        return w, h, "gif"
    if b[:4] == b"RIFF" and b[8:12] == b"WEBP":
        chunk = b[12:16]
        if chunk == b"VP8X":
            w = 1 + int.from_bytes(b[24:27], "little")
            h = 1 + int.from_bytes(b[27:30], "little")
            return w, h, "webp"
        if chunk == b"VP8 ":
            w, h = struct.unpack("<HH", b[26:30])
            return w & 0x3FFF, h & 0x3FFF, "webp"
        if chunk == b"VP8L":
            bits = int.from_bytes(b[21:25], "little")
            return (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1, "webp"
        return None, None, "webp"
    if b[:2] == b"\xff\xd8":
        i = 2
        while i + 9 < len(b):
            if b[i] != 0xFF:
                i += 1
                continue
            marker = b[i + 1]
            if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
                i += 2
                continue
            seg_len = struct.unpack(">H", b[i + 2:i + 4])[0]
            if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                h, w = struct.unpack(">HH", b[i + 5:i + 9])
                return w, h, "jpg"
            i += 2 + seg_len
        return None, None, "jpg"
    return None, None, ""


class Store:
    """Index of everything already saved (rebuilt from sidecars). New images go to RAW; with D3_RAW set to another
    folder the main D3 folder is indexed too, so a fresh set never repeats a D3 image (same bytes or same URL)."""

    def __init__(self) -> None:
        self.by_sha: dict[str, Path] = {}
        self.by_url: dict[str, Path] = {}
        self.by_key: dict[str, Path] = {}
        sides = list(MAIN_RAW.glob("*/*.json")) + (list(RAW.glob("*/*.json")) if RAW != MAIN_RAW else [])
        for side in sides:
            try:
                m = json.loads(side.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            img = side.with_name(m.get("file_name", ""))
            if not img.exists():
                continue
            self.by_sha[m["sha256"]] = img
            self.by_url[m["source_url"]] = img
            if m.get("source_key"):
                self.by_key[m["source_key"]] = img

    def has_url(self, url: str) -> Path | None:
        return self.by_url.get(url)

    def has_key(self, key: str) -> Path | None:
        return self.by_key.get(key)

    def store_image(self, provider: str, date: str, body: bytes, meta: dict, source_key: str | None = None):
        """Save one image. date is YYYY-MM-DD (schedule date). Returns (path, status) where status is
        'saved', 'dup-sha' (identical bytes already stored) or 'not-image'."""
        w, h, ext = image_size(body)
        if not ext or w is None:
            return None, "not-image"
        digest = sha256(body)
        if digest in self.by_sha:
            return self.by_sha[digest], "dup-sha"
        region, _author = PROVIDERS[provider]
        folder = RAW / provider
        folder.mkdir(parents=True, exist_ok=True)
        ymd = date.replace("-", "")
        n = 1
        while list(folder.glob(f"{provider}_{ymd}_{n}.*")):
            n += 1
        name = f"{provider}_{ymd}_{n}.{ext}"
        path = folder / name
        path.write_bytes(body)
        side = {
            "file_name": name,
            "provider": provider,
            "region": region,
            "schedule_date": date,
            "source_url": meta["source_url"],
            "page_url": meta.get("page_url"),
            "fetched_at": meta.get("fetched_at") or now_kyiv(),
            "published_at": meta.get("published_at"),
            "sha256": digest,
            "width": w,
            "height": h,
            "bytes": len(body),
        }
        if source_key:
            side["source_key"] = source_key
        for k, v in meta.items():
            if k not in side:
                side[k] = v
        path.with_suffix(".json").write_text(json.dumps(side, ensure_ascii=False, indent=1), encoding="utf-8")
        self.by_sha[digest] = path
        self.by_url[meta["source_url"]] = path
        if source_key:
            self.by_key[source_key] = path
        return path, "saved"


# ---------------- labels ----------------

def hm_to_min(s: str) -> int:
    hh, mm = s.strip().split(":")
    v = int(hh) * 60 + int(mm)
    if not (0 <= v <= 24 * 60):
        raise ValueError(f"bad time {s}")
    return v


def slot_for(minutes: list[int]) -> int | None:
    """Largest slot (60, 30, 15) that all boundaries fit into."""
    for slot in (60, 30, 15):
        if all(m % slot == 0 for m in minutes):
            return slot
    return None


def cells_from_off_intervals(intervals: list[tuple[int, int]], slot: int, off: str = "off") -> list[str]:
    n = 24 * 60 // slot
    cells = ["on"] * n
    for a, b in intervals:
        if b == 0 and a > 0:
            b = 24 * 60  # "22:00 - 00:00" means until midnight
        if b < a:
            raise ValueError(f"interval {a}-{b} goes backwards")
        for i in range(a // slot, b // slot):
            cells[i] = off
    return cells


def make_label(provider: str, date: str, slot_minutes: int, cells: dict[str, list[str]], layout_note: str,
               label_source: str, extra: dict | None = None) -> dict:
    region, _ = PROVIDERS[provider]
    queues = list(cells.keys())
    n = 24 * 60 // slot_minutes
    for q, row in cells.items():
        if len(row) != n:
            raise ValueError(f"queue {q}: {len(row)} cells, expected {n}")
        bad = set(row) - {"on", "off", "maybe"}
        if bad:
            raise ValueError(f"queue {q}: bad values {bad}")
    lab = {
        "provider": provider,
        "region": region,
        "date": date,
        "slot_minutes": slot_minutes,
        "queues": queues,
        "cells": cells,
        "table_bbox": None,
        "layout_note": layout_note,
        "label_source": label_source,
    }
    if extra:
        lab.update(extra)
    return lab


def write_label(image_path: Path, label: dict) -> Path:
    ANN.mkdir(parents=True, exist_ok=True)
    out = ANN / (image_path.stem + ".json")
    out.write_text(dumps_label(label), encoding="utf-8")
    return out


def dumps_label(label: dict) -> str:
    """Pretty JSON with one line per queue row in "cells" (valid JSON, easy to diff by eye)."""
    head = {k: v for k, v in label.items() if k != "cells"}
    rows = ",\n".join(f"  {json.dumps(q, ensure_ascii=False)}: {json.dumps(r)}" for q, r in label["cells"].items())
    body = json.dumps(head, ensure_ascii=False, indent=1)
    return body[:-2] + ',\n "cells": {\n' + rows + "\n }\n}\n"


def uk_month_date(text: str, year_hint: int) -> str | None:
    """'3 грудня' -> YYYY-MM-DD using year_hint."""
    months = {"січня": 1, "лютого": 2, "березня": 3, "квітня": 4, "травня": 5, "червня": 6, "липня": 7,
              "серпня": 8, "вересня": 9, "жовтня": 10, "листопада": 11, "грудня": 12}
    m = re.search(r"(\d{1,2})\s+(" + "|".join(months) + r")", text.lower())
    if not m:
        return None
    return f"{year_hint:04d}-{months[m.group(2)]:02d}-{int(m.group(1)):02d}"
