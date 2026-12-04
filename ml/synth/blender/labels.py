"""Label rules of the Blender renders, shared by render_charge.py (inside Blender) and the tests.

Pure Python on purpose: Blender's interpreter has no numpy/cv2 from ml/.venv.

  python -m synth.blender.labels <frames dir>   # rewrite labels_*.jsonl by the rule (keeps .bak)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

# Unlit segments darker than this under a flashlight are as good as invisible on the photo.
OFF_DIM_VISIBLE = 0.12


def total_visible(n_lit: int, n_segments: int, lighting: str, off_dim: float | None) -> int:
    """Can the total number of segments be read from the picture (led_v1 contract, T-032 remark 3)?

    All segments lit: yes, every one of them glows. Dark room: the unlit segments are lit by nothing,
    so no. Day: yes. Flashlight: yes unless the unlit segments are nearly black.
    """
    if n_lit >= n_segments:
        return 1
    if lighting == "dark":
        return 0
    if lighting == "day":
        return 1
    if off_dim is None:
        raise ValueError("flashlight frame without off_dim: use relabel_row for rows rendered before T-084 review")
    return int(off_dim >= OFF_DIM_VISIBLE)


def relabel_row(row: dict) -> dict:
    """The rule applied to an already rendered LED row.

    Rows rendered before the review fix have no off_dim; for them the recorded total_visible of a
    partly lit day or flashlight frame already is the off_dim test, so it is kept.
    """
    if row.get("kind") != "led":
        return row
    out = dict(row)
    if row["n_lit"] >= row["n_segments"] or row["lighting"] == "dark" or "off_dim" in row:
        out["total_visible"] = total_visible(row["n_lit"], row["n_segments"], row["lighting"], row.get("off_dim"))
    return out


def relabel_dir(frames: Path) -> dict[str, int]:
    changed = {"to_1": 0, "to_0": 0, "rows": 0}
    for f in sorted(frames.glob("labels_*.jsonl")):
        lines = [line for line in f.read_text(encoding="utf-8").splitlines() if line.strip()]
        rows = [json.loads(line) for line in lines]
        new = [relabel_row(r) for r in rows]
        for a, b in zip(rows, new, strict=True):
            changed["rows"] += 1
            if a.get("total_visible") != b.get("total_visible"):
                changed["to_1" if b["total_visible"] else "to_0"] += 1
        bak = f.with_suffix(".jsonl.bak")
        if not bak.exists():
            bak.write_text("\n".join(lines) + "\n", encoding="utf-8")
        f.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in new), encoding="utf-8")
    return changed


if __name__ == "__main__":
    print(relabel_dir(Path(sys.argv[1])))
