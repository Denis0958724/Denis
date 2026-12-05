"""Find schedule tables and their cell grid with classical image processing.

A schedule table is a set of equally spaced time columns (24 hours or 48 half-hours, or 24
half-hours per half-day when the day is split into two stacked tables) crossed by equally spaced
queue rows. Grid lines are either dark (black or grey rules on white) or light (white gaps between
coloured cells), so both polarities are tried and the more regular result wins.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import cv2
import numpy as np


@dataclass
class Grid:
    xs: list[float]            # x of column boundaries of the time cells (len = n_cols + 1)
    ys: list[float]            # y of row boundaries of the queue rows (len = n_rows + 1)
    label_x0: float            # left edge of the row-label area
    polarity: str              # "dark" or "light" lines
    score: float = 0.0
    header_y0: float = 0.0     # top of the header band above the rows
    notes: list[str] = field(default_factory=list)
    line_ys: list[float] = field(default_factory=list)  # every horizontal rule seen in the table region

    @property
    def n_cols(self) -> int:
        return len(self.xs) - 1

    @property
    def n_rows(self) -> int:
        return len(self.ys) - 1

    @property
    def bbox(self) -> tuple[int, int, int, int]:
        return int(self.label_x0), int(self.ys[0]), int(self.xs[-1] - self.label_x0), int(self.ys[-1] - self.ys[0])


def _line_masks(gray: np.ndarray, polarity: str) -> tuple[np.ndarray, np.ndarray]:
    """Binary masks of long horizontal and vertical thin lines of the given polarity."""
    h, w = gray.shape
    k = cv2.getStructuringElement(cv2.MORPH_RECT, (7, 7))
    if polarity == "dark":
        resp = cv2.morphologyEx(gray, cv2.MORPH_BLACKHAT, k)
        thr = max(12, float(np.percentile(resp, 90)))
    elif polarity == "light":
        resp = cv2.morphologyEx(gray, cv2.MORPH_TOPHAT, k)
        thr = max(12, float(np.percentile(resp, 90)))
    else:  # faint rules that are darker than white cells but lighter than shaded ones
        resp = np.maximum(cv2.morphologyEx(gray, cv2.MORPH_BLACKHAT, k), cv2.morphologyEx(gray, cv2.MORPH_TOPHAT, k))
        thr = max(6, float(np.percentile(resp, 85)))
    m = (resp > thr).astype(np.uint8)
    hk = cv2.getStructuringElement(cv2.MORPH_RECT, (max(15, w // 40), 1))
    vk = cv2.getStructuringElement(cv2.MORPH_RECT, (1, max(10, h // 60)))
    horiz = cv2.morphologyEx(m, cv2.MORPH_OPEN, hk)
    vert = cv2.morphologyEx(m, cv2.MORPH_OPEN, vk)
    return horiz, vert


def _peaks(profile: np.ndarray, min_frac: float) -> list[float]:
    """Centres of runs where the projection exceeds min_frac of its maximum."""
    if profile.max() <= 0:
        return []
    on = profile >= profile.max() * min_frac
    out, start = [], None
    for i, v in enumerate(on):
        if v and start is None:
            start = i
        elif not v and start is not None:
            out.append((start + i - 1) / 2)
            start = None
    if start is not None:
        out.append((start + len(on) - 1) / 2)
    return out


def _merge_close(pos: list[float]) -> list[float]:
    """Merge double rules (gaps between queue blocks) into one boundary at their midpoint."""
    pos = sorted(pos)
    if len(pos) < 3:
        return pos
    d = np.diff(pos)
    thr = max(3.0, 0.35 * float(np.median(d)))
    out = [pos[0]]
    for p in pos[1:]:
        if p - out[-1] < thr:
            out[-1] = (out[-1] + p) / 2
        else:
            out.append(p)
    return out


def _extend_run(run: list[float], filled, lo: float, hi: float, limit: int) -> list[float]:
    """Add one boundary at either end while the strip beyond it is filled like a cell.

    White separators between coloured cells blend into a white page at the table edge, so the
    outermost boundaries are not seen as lines; the cells themselves are still there.
    `filled(a, b)` returns the share of non-background pixels between coordinates a and b.
    """
    run = list(run)
    step = (run[-1] - run[0]) / (len(run) - 1)
    m = max(2.0, step * 0.08)
    for _ in range(2):
        if len(run) - 1 >= limit:
            break
        a = run[0] - step
        if a >= lo - step * 0.5 and filled(a + m, run[0] - m) > 0.6 and filled(a - m - 3, a - m) < 0.3:
            run.insert(0, a)
        if len(run) - 1 >= limit:
            break
        b = run[-1] + step
        if b <= hi + step * 1.5 and filled(run[-1] + m, b - m) > 0.6 and filled(b + m, b + m + 3) < 0.3:
            run.append(b)
    return run


def _share(mask: np.ndarray, y0: float, y1: float, x0: float, x1: float) -> float:
    h, w = mask.shape
    ya, yb = int(max(0, y0)), int(min(h, y1))
    xa, xb = int(max(0, x0)), int(min(w, x1))
    if yb <= ya or xb <= xa:
        return 0.0
    return float(mask[ya:yb, xa:xb].mean())


def _regular_runs(pos: list[float], min_len: int, tol: float = 0.12) -> list[list[float]]:
    """All maximal runs of nearly equally spaced positions (at least min_len cells)."""
    pos = sorted(pos)
    n = len(pos)
    runs: list[list[float]] = []
    for i in range(n):
        for j in range(i + 1, min(n, i + 6)):
            step = pos[j] - pos[i]
            if step < 4:
                continue
            run = [pos[i], pos[j]]
            last = pos[j]
            k = j + 1
            while k < n:
                d = pos[k] - last
                if abs(d - step) <= tol * step:
                    run.append(pos[k])
                    last = pos[k]
                    k += 1
                elif d < step * (1 - tol):
                    k += 1  # extra line inside a cell (text, icon): skip
                else:
                    break
            if len(run) - 1 >= min_len:
                runs.append(run)
    # keep maximal, non-dominated runs
    runs.sort(key=lambda r: -len(r))
    keep: list[list[float]] = []
    for r in runs:
        if not any(r[0] >= k[0] - 2 and r[-1] <= k[-1] + 2 and len(r) <= len(k) for k in keep):
            keep.append(r)
    return keep


def _snap_cols(n: int) -> int | None:
    for target in (48, 24, 12):
        if abs(n - target) <= 1:
            return target
    return None


def _quantize_cols(cols: list[float], target: int) -> list[float]:
    """Rebuild a column run that has one spurious or missing boundary at the exact target.

    The time grid is equally spaced by definition, so when the detected count differs from the
    target by one (a faint extra rule or a line the morphology missed) the boundaries are rebuilt
    from the run's own extent. Without this, ``_day_layout`` rejects an otherwise good grid
    (khmelnytskyi light-line tables: 25 detected columns for a 24-column day).
    """
    if len(cols) - 1 == target:
        return cols
    step = (cols[-1] - cols[0]) / target
    return [cols[0] + i * step for i in range(target + 1)]


def find_grids(img_rgb: np.ndarray) -> list[Grid]:
    gray = cv2.cvtColor(img_rgb, cv2.COLOR_RGB2GRAY)
    h, w = gray.shape
    border = np.concatenate([img_rgb[0], img_rgb[-1], img_rgb[:, 0], img_rgb[:, -1]]).astype(np.float32)
    page = np.median(border, axis=0)
    nonbg = (np.abs(img_rgb.astype(np.float32) - page).sum(2) > 30).astype(np.float32)
    found: list[Grid] = []
    for polarity in ("dark", "light", "any"):
        horiz, vert = _line_masks(gray, polarity)
        # candidate tables: connected regions of the combined line mask
        both = cv2.dilate(cv2.bitwise_or(horiz, vert), np.ones((5, 5), np.uint8))
        n, _, stats, _ = cv2.connectedComponentsWithStats(both)
        for i in range(1, n):
            x, y, bw, bh, _area = stats[i]
            if bw < w * 0.3 or bh < h * 0.08:
                continue
            sub_v = vert[y:y + bh, x:x + bw]
            sub_h = horiz[y:y + bh, x:x + bw]
            col_prof = sub_v.sum(0).astype(np.float32)
            row_prof = sub_h.sum(1).astype(np.float32)
            xs_all = _merge_close([x + p for p in _peaks(col_prof, 0.25)])
            ys_all = _merge_close([y + p for p in _peaks(row_prof, 0.25)])
            col_runs = _regular_runs(xs_all, 10)
            row_runs = _regular_runs(ys_all, 4)
            if not col_runs or not row_runs:
                continue
            cols = max(col_runs, key=len)
            for rows in row_runs:
                if rows[-1] - rows[0] < bh * 0.3:
                    continue
                y0, y1 = rows[0], rows[-1]
                cols_e = _extend_run(cols, lambda a, b, y0=y0, y1=y1: _share(nonbg, y0, y1, a, b),
                                     x, x + bw, 48 if len(cols) - 1 > 26 else 24)
                raw_cols = len(cols_e) - 1
                target_cols = _snap_cols(raw_cols)
                if not target_cols:
                    continue
                cols_e = _quantize_cols(cols_e, target_cols)
                x0c, x1c = cols_e[0], cols_e[-1]
                rows_e = _extend_run(rows, lambda a, b, x0c=x0c, x1c=x1c: _share(nonbg, a, b, x0c, x1c), y, y + bh, 64)
                g = Grid(xs=cols_e, ys=rows_e, label_x0=float(x), polarity=polarity, header_y0=float(y),
                         line_ys=list(ys_all))
                exact = raw_cols == target_cols  # the detector saw exactly the target count without the snap
                g.score = len(cols_e) * len(rows_e) * (1.0 if exact else 0.8)
                found.append(g)
    # deduplicate overlapping grids, keep the highest score
    found.sort(key=lambda g: -g.score)
    out: list[Grid] = []
    for g in found:
        bx, by, bw, bh = g.bbox
        dup = False
        for o in out:
            ox, oy, ow, oh = o.bbox
            ix = max(0, min(bx + bw, ox + ow) - max(bx, ox))
            iy = max(0, min(by + bh, oy + oh) - max(by, oy))
            if ix * iy > 0.5 * min(bw * bh, ow * oh):
                dup = True
                break
        if not dup:
            out.append(g)
    out.sort(key=lambda g: g.ys[0])
    return out


def _label_blank(gray: np.ndarray, x0: float, x1: float, y0: float, y1: float) -> bool:
    """True when the row-label strip of one row holds no text (dark ink under 0.5 % of its pixels)."""
    mx, my = (x1 - x0) * 0.05, (y1 - y0) * 0.2
    ya, yb, xa, xb = int(y0 + my), int(y1 - my), int(x0 + mx), int(x1 - mx)
    if yb <= ya or xb <= xa:
        return True
    return float((gray[ya:yb, xa:xb] < 128).mean()) < 0.005


def complete_rows(img_rgb: np.ndarray, g: Grid, target: int = 12) -> tuple[Grid, str | None]:
    """T-099: bring a queue-row run that is not 6 or 12 rows to the 12 sub-queue rows of the day.

    Khmelnytskyi tables (light rules) have rows of slightly different height (the first one taller), so the
    equal-spacing run stops after 8 rows and the top queues 1.1-2.2 are lost; the newer design adds an empty
    band between the header and the rows, giving 13. Only rules the detector really saw are added (one at a time,
    0.75-1.3 of the run's step from the current edge), and only rows whose label strip is empty are dropped.
    Grids with 6 or 12 rows are returned unchanged, so the other providers cannot be affected.
    """
    if g.n_rows in (6, target) or g.n_rows < 4 or not g.line_ys:
        return g, None
    ys = list(g.ys)
    step = float(np.median(np.diff(ys)))
    lines = sorted(g.line_ys)
    while len(ys) - 1 < target:
        up = [p for p in lines if ys[0] - 1.3 * step <= p <= ys[0] - 0.75 * step]
        down = [p for p in lines if ys[-1] + 0.75 * step <= p <= ys[-1] + 1.3 * step]
        if up:
            ys.insert(0, max(up))
        elif down:
            ys.append(min(down))
        else:
            break
    gray = cv2.cvtColor(img_rgb, cv2.COLOR_RGB2GRAY)
    while len(ys) - 1 > target:
        if _label_blank(gray, g.label_x0, g.xs[0], ys[0], ys[1]):
            ys.pop(0)
        elif _label_blank(gray, g.label_x0, g.xs[0], ys[-2], ys[-1]):
            ys.pop()
        else:
            break
    if len(ys) - 1 != target:
        return g, None
    note = f"rows_completed={g.n_rows}->{target}"
    return Grid(xs=g.xs, ys=ys, label_x0=g.label_x0, polarity=g.polarity, score=g.score, header_y0=g.header_y0,
                notes=g.notes + [note], line_ys=g.line_ys), note


def draw(img_rgb: np.ndarray, grids: list[Grid]) -> np.ndarray:
    out = img_rgb.copy()
    for g in grids:
        for x in g.xs:
            cv2.line(out, (int(x), int(g.ys[0])), (int(x), int(g.ys[-1])), (255, 0, 0), 1)
        for y in g.ys:
            cv2.line(out, (int(g.xs[0]), int(y)), (int(g.xs[-1]), int(y)), (0, 160, 0), 1)
        cv2.rectangle(out, (int(g.label_x0), int(g.ys[0])), (int(g.xs[0]), int(g.ys[-1])), (200, 0, 200), 2)
    return out
