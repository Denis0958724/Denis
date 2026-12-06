"""One-call schedule photo parsing for the server fallback (T-034c).

`parse_schedule_photo(img_rgb, models_dir)` builds the models it needs from
ml/models/manifest.json on first use (the digit reader for card/list layouts and the TableUNet
for grid layouts), runs the combination chosen on train/val of D3 (`grid-text-seg`: grid
parser, text reader, network) and returns a ParseResult. Everything is lazy so the server can
import this module without the ML dependencies installed: it raises the same 503 reasons the
/v1/infer endpoints use when the models or onnxruntime are missing.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np

from schedparse.parse import ParseResult


def _manifest_entry(models_dir, name: str) -> dict[str, Any]:
    import json

    path = models_dir / "manifest.json"
    if not path.is_file():
        raise RuntimeError(f"manifest.json not found in {models_dir}")
    data = json.loads(path.read_text(encoding="utf-8"))
    entry = next((m for m in data.get("models", []) if m.get("name") == name), None)
    if entry is None or not (models_dir / entry.get("file", "")).is_file():
        raise RuntimeError(f"model {name!r} is not in {models_dir}")
    return entry


def _onnx_session(models_dir, name: str):
    import onnxruntime as ort

    entry = _manifest_entry(models_dir, name)
    so = ort.SessionOptions()
    so.intra_op_num_threads = 2
    # The INT8 models are QDQ graphs. Fused into integer kernels they give CPU-dependent answers
    # (u8s8 sums saturate on CPUs without VNNI): on the hosted server Chernihiv cards fell from
    # 94 % to 17 % of cells. Unfused, the convolutions run in float and agree on every CPU (T-138).
    so.add_session_config_entry("session.disable_quant_qdq", "1")
    return ort.InferenceSession(str(models_dir / entry["file"]), so,
                                providers=["CPUExecutionProvider"]), entry


_CACHE: dict[str, tuple[Any, Any]] = {}


def _models_for(models_dir) -> tuple[Any, Any]:
    """(digits reader, seg parser) for one models directory, built once and reused.

    The server answers many photos; building an onnxruntime session per request would be
    wasteful. The key is the resolved models directory, so tests pointing at fixtures still
    get their own pair.
    """
    key = str(Path(models_dir).resolve())
    if key not in _CACHE:
        _CACHE[key] = (make_digits_reader(models_dir), make_seg_parser(models_dir))
    return _CACHE[key]


def reset_models_cache() -> None:
    _CACHE.clear()


def _ctc_greedy(lp: np.ndarray) -> list[int]:
    idx = lp.argmax(-1)
    out: list[int] = []
    prev = 0
    for i in idx:
        if i != 0 and int(i) != prev:
            out.append(int(i))
        prev = int(i)
    return out


def _decode_ctc(lp: np.ndarray, charset: str) -> tuple[str, float]:
    """Best-path CTC decode with an honest confidence: the minimum per-character probability.

    The bug this replaces (found in the T-087 review): the decoder collapsed the symbols first and
    then indexed the probability matrix with those collapsed positions, so the confidence came from
    the wrong timesteps and was ~0 even for a clean read, and `cell_confidence_min` of a card parse
    was 0. Here the loop walks the real timesteps, collapses repeats as it goes, and keeps the max
    probability of each emitted character.
    """
    idx = lp.argmax(-1)
    pmax = np.exp(lp.max(-1))
    chars: list[str] = []
    confs: list[float] = []
    prev = 0
    for t, i in enumerate(idx):
        i = int(i)
        if i != 0 and i != prev and i - 1 < len(charset):
            chars.append(charset[i - 1])
            confs.append(float(pmax[t]))
        prev = i
    return "".join(chars), (min(confs) if confs else 0.0)


def _digits_entry_name(models_dir) -> str:
    """The table-tuned digit reader when the manifest has it (T-080), the display reader otherwise."""
    try:
        _manifest_entry(models_dir, "digits_tables")
        return "digits_tables"
    except RuntimeError:
        return "digits"


def make_digits_reader(models_dir):
    """(crops -> [(text, conf)]) over the digit reader, exactly like eval_schedule_parser.py."""
    import cv2

    session, entry = _onnx_session(models_dir, _digits_entry_name(models_dir))
    _, _, h, w = (int(v) for v in entry["input"]["shape"])
    charset = entry["output"]["charset"]
    iname = entry["input"]["name"]

    def letterbox(g: np.ndarray) -> np.ndarray:
        hh, ww = g.shape
        s = min(h / hh, w / ww)
        nh, nw = max(1, round(hh * s)), max(1, round(ww * s))
        r = cv2.resize(g, (nw, nh), interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_LINEAR)
        border = np.concatenate([r[0], r[-1], r[:, 0], r[:, -1]])
        fill = int(np.median(border))
        top = (h - nh) // 2
        left = (w - nw) // 2
        return cv2.copyMakeBorder(r, top, h - nh - top, left, w - nw - left,
                                  cv2.BORDER_CONSTANT, value=fill)

    def reader(crops: list[np.ndarray]) -> list[tuple[str, float]]:
        if not crops:
            return []
        xs = []
        for c in crops:
            g = letterbox(cv2.cvtColor(c, cv2.COLOR_RGB2GRAY))
            xs.append(((g.astype(np.float32) / 255.0 - 0.5) / 0.5)[None, None])
        out = []
        # In small batches: unfused (T-138) the reader runs in float, and one batch of every crop
        # of a photo (170+ on Chernihiv) took the server to ~900 MB, over the 512 MB of the free
        # host. Each crop is read on its own, so the batch size does not change any answer (T-146).
        for i in range(0, len(xs), READER_BATCH):
            logprobs = session.run(None, {iname: np.concatenate(xs[i:i + READER_BATCH], 0)})[0]
            for lp in logprobs:
                out.append(_decode_ctc(lp, charset))
        return out

    return reader


# Crops per digit-reader call. 16 keeps the whole schedule parse near 270 MB peak (all crops at
# once: ~920 MB; 8: ~210 MB); measured on Sumy, Chernihiv and Khmelnytskyi photos (T-146).
READER_BATCH = 16


def make_seg_parser(models_dir):
    """SegParser over the exported TableUNet (ml/schedparse/segparse.py)."""
    from schedparse.segparse import SegParser

    entry = _manifest_entry(models_dir, "table_seg")
    return SegParser(onnx_path=models_dir / entry["file"])


def parse_schedule_photo(img_rgb: np.ndarray, models_dir) -> ParseResult:
    """grid parser -> card grid -> text reader -> network, the mode chosen on train/val of D3.

    The card grid sits between the grid and the text reader: a card layout is more specific than
    loose text lines, and `parse_image` tries it only when no classic grid was found (T-087).
    """
    from schedparse.parse import parse_image

    text_reader, seg = _models_for(models_dir)
    res = parse_image(img_rgb, text_reader=text_reader)
    if res.queues:
        return res
    return seg(img_rgb)
