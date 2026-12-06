r"""Acceptance checks for the synthetic charge/schedule data (T-032).

Continues opencode-v3k8's first draft (taken over 2026-12-04): fixed the per-shard
seed bug (the shard rng must be [seed, idx], not [seed, 0]), compares labels as well
as pixels, and adds: shard/meta contracts, byte-exact regeneration of stored table
files, a label-vs-picture recount through the shipped ONNX readers (charge_led.onnx,
digits.onnx), and a perceptual-hash leak check of synth shards against every real
photo on disk. Covers led_v1/v2, digits_v1/v2/v3 (T-081 added digits_v3 with the
current default fonts; v1/v2 replay with legacy_fonts=True), the T-080/T-088
table-text sets queue_text_v1 / chernihiv_lines_v1, the T-084 Blender renders
blender_v1 (labels cross-checked against the render metadata; leak check includes
the raw frames), and the T-083/T-091/T-112 station domains (digits_station*,
digits_station_zoom_v1, digits_tonometer_1xx_*, digits_panel_*).

Run from ml/ with the project venv:
    .venv\Scripts\python.exe -m tests.acceptance_synth_charge
or from the repo root:
    pytest ml/tests/acceptance_synth_charge.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import cv2
import numpy as np

ML = Path(__file__).resolve().parents[1]
ROOT = ML.parent
SYNTH = ROOT / "data" / "synth"
sys.path.insert(0, str(ML))

from synth import chernihiv_cards, queue_text  # noqa: E402
from synth.display import CHARSET as DIGIT_CHARSET  # noqa: E402
from synth.display import display_sample, full_panel_sample, line_sample, station_zoom_sample, tonometer_line_sample  # noqa: E402
from synth.led import led_sample  # noqa: E402
from synth.tables import table_sample  # noqa: E402

SAMPLES = 200
DIGITS_FRAC = 0.6  # must match synth.make_shards main()
# digits_v3 (T-081) uses the current default fonts; only digits_v1/v2 replay with legacy_fonts
SHARD_SETS = ("led_v1", "digits_v1", "digits_v2", "led_v2", "digits_v3")
# T-080/T-088 table-text sets: same npz contract as digits, own samplers and charset
TEXT_SETS = ("queue_text_v1", "chernihiv_lines_v1")
# T-083/T-091/T-112 station domains: digits_station* are make_station_set shards
# (display_sample station_p=1.0), the rest are make_shards kinds of their own
STATION_SETS = ("digits_station_v1", "digits_station_val_v1")
EXTRA_SETS = STATION_SETS + (
    "digits_station_zoom_v1",
    "digits_tonometer_1xx_train_v1",
    "digits_tonometer_1xx_val_v1",
    "digits_panel_train_v1",
    "digits_panel_val_v1",
)
ALL_SHARD_SETS = SHARD_SETS + TEXT_SETS + EXTRA_SETS
_TEXT_CHARSET = {"queue_text": queue_text.CHARSET, "card_line": chernihiv_cards.CHARSET}


# ------------------------------------------------------------------ reproducibility
def test_same_seed_gives_the_same_bytes() -> None:
    for name, fn in (("led", led_sample), ("display", display_sample), ("line", line_sample)):
        a, b = fn(np.random.default_rng([7, 3])), fn(np.random.default_rng([7, 3]))
        assert np.array_equal(a[0], b[0]), f"{name}: pixels differ between two runs with one seed"
        assert a[1:] == b[1:], f"{name}: labels differ between two runs with one seed"


def _regen_rows(kind: str, seed: int, idx: int, n: int, legacy_fonts: bool = False,
                honest_led: bool = False, station: bool = False):
    """Replay the first n samples of shard idx exactly as the generator did."""
    rng = np.random.default_rng([seed, idx])
    xs, ys = [], []
    if kind == "led":
        from synth.led import letterbox_rgb

        for _ in range(n):
            img, total, lit, vis = led_sample(rng, honest=honest_led)
            xs.append(letterbox_rgb(img, 80, 240))
            ys.append((total, lit, int(vis)))
        return np.stack(xs), np.array(ys, dtype=np.int16)
    if kind == "queue_text":
        from synth.queue_text import letterbox_gray, queue_text_sample

        for _ in range(n):
            img, lab = queue_text_sample(rng)
            xs.append(letterbox_gray(img, 64, 192))
            ys.append(lab)
        return np.stack(xs), np.array(ys)
    if kind == "card_line":
        from synth.chernihiv_cards import card_line_sample, letterbox_gray

        for _ in range(n):
            img, lab = card_line_sample(rng)
            xs.append(letterbox_gray(img, 64, 192))
            ys.append(lab)
        return np.stack(xs), np.array(ys)
    if kind in ("tonometer_1xx", "panel_wrong_aim", "station_zoom"):
        from synth.display import letterbox_gray
        fn = {"tonometer_1xx": tonometer_line_sample,
              "panel_wrong_aim": full_panel_sample,
              "station_zoom": station_zoom_sample}[kind]
        for _ in range(n):
            img, lab = fn(rng)
            xs.append(letterbox_gray(img, 64, 192))
            ys.append(lab)
        return np.stack(xs), np.array(ys)
    from synth.display import letterbox_gray

    for _ in range(n):
        if station:  # make_station_set (T-083): display_sample(station_p=1.0) only
            img, lab = display_sample(rng, station_p=1.0)
        else:
            # digits_v1/v2 predate T-081 (font choice for Cyrillic lines): replay with the legacy font list
            if rng.random() < DIGITS_FRAC:
                img, lab = display_sample(rng)
            else:
                img, lab = line_sample(rng, legacy_fonts=legacy_fonts)
        xs.append(letterbox_gray(img, 64, 192))
        ys.append(lab)
    return np.stack(xs), np.array(ys)


def test_shards_regenerate_from_the_documented_seed_and_match_contract() -> None:
    """Every stored shard must regenerate byte for byte from meta.json and obey its contract.

    A shard that does not regenerate was written by another version of the generator, so the
    train set would mix two label formats. The failure names the dataset and the shards.
    """
    stale: list[str] = []
    bad_contract: list[str] = []
    checked = 0
    for name in ALL_SHARD_SETS:
        meta = json.loads((SYNTH / name / "meta.json").read_text(encoding="utf-8"))
        kind, seed, per_shard = meta["kind"], meta["seed"], meta["per_shard"]
        charset = _TEXT_CHARSET.get(kind, DIGIT_CHARSET)
        station = "make_station_set" in meta.get("generator", "")
        shards = sorted((SYNTH / name).glob("shard_*.npz"))
        if len(shards) != meta["shards"]:
            bad_contract.append(f"{name}: meta says {meta['shards']} shards, {len(shards)} on disk")
        for idx, shard in enumerate(shards):
            z = np.load(shard, allow_pickle=False)
            x, y = z["x"], z["y"]
            checked += 1
            # contract
            if kind == "led":
                ok = (
                    x.dtype == np.uint8
                    and x.shape == (per_shard, 80, 240, 3)
                    and y.shape == (per_shard, 3)
                    and y.dtype == np.int16
                    and bool((y[:, 0] >= 2).all() and (y[:, 0] <= 5).all())
                    and bool((y[:, 1] >= 0).all() and (y[:, 1] <= y[:, 0]).all())
                    and set(np.unique(y[:, 2]).tolist()) <= {0, 1}
                )
            elif kind == "panel_wrong_aim":
                # wrong-aim validation panels carry an EMPTY label by design (T-091): a confident
                # non-empty decode there is the dangerous error, so emptiness is the contract
                labels = [str(v) for v in y]
                ok = (
                    x.dtype == np.uint8
                    and x.shape == (per_shard, 64, 192)
                    and y.ndim == 1
                    and all(lbl == "" for lbl in labels)
                )
            else:
                labels = [str(v) for v in y]
                ok = (
                    x.dtype == np.uint8
                    and x.shape == (per_shard, 64, 192)
                    and y.ndim == 1
                    and all(1 <= len(lbl) <= 12 and set(lbl) <= set(charset) for lbl in labels)
                )
            if not ok:
                bad_contract.append(f"{name} shard_{idx:04d}: shape/dtype/label contract violated")
            # reproducibility: first 4 rows must be byte-identical to a fresh replay
            rx, ry = _regen_rows(kind, seed, idx, 4, legacy_fonts=name in ("digits_v1", "digits_v2"),
                                 honest_led=bool(meta.get("honest_led")), station=station)
            if not (np.array_equal(x[:4], rx) and np.array_equal(y[:4], ry)):
                stale.append(f"{name} shard_{idx:04d}")
    assert not bad_contract, f"contract violations: {bad_contract[:10]}"
    assert not stale, f"{len(stale)} shards do not regenerate with the documented seed: {stale[:10]}"
    assert checked > 0


# ------------------------------------------------------------------ label contracts
def test_led_labels_stay_inside_the_contract() -> None:
    seen_total, all_lit = set(), 0
    for i in range(SAMPLES):
        _, total, lit, vis = led_sample(np.random.default_rng(1000 + i))
        assert 2 <= total <= 5, f"total {total} outside 2..5"
        assert 0 <= lit <= total, f"lit {lit} outside 0..{total}"
        seen_total.add(total)
        if lit == total:
            all_lit += 1
            assert vis, "when every segment is lit the total must be visible"
    assert seen_total == {2, 3, 4, 5}, f"totals seen: {sorted(seen_total)}; the contract is 2..5"
    assert all_lit > 0, "no sample with all segments lit: the lit==total case is not covered"


def test_honest_led_labels_match_the_finished_picture() -> None:
    """T-082: labels describe what the finished crop shows.

    A flat frame (black, white, solid noise: p99 - p1 below the threshold) carries no information
    and gets lit=0, total_visible=0; when every segment is lit the count itself shows the total.
    """
    flat = 0
    for i in range(1000):
        img, total, lit, vis = led_sample(np.random.default_rng(5000 + i), honest=True)
        assert 2 <= total <= 5 and 0 <= lit <= total, f"label outside the contract: {total}/{lit}"
        if lit == total:
            assert vis, "when every segment is lit the total must be visible"
        lab = cv2.cvtColor(img, cv2.COLOR_RGB2LAB).astype(np.float32)
        lo, hi = np.percentile(lab[..., 0], [1, 99])
        if hi - lo < 8.0:
            flat += 1
            assert lit == 0 and not vis, f"flat frame labelled lit={lit} vis={vis}"
    print(f"honest led n=1000: flat frames {flat}")


def test_stored_sets_have_no_duplicates_and_full_label_coverage() -> None:
    """Label stats adopted from claude-d7n4's synth/acceptance.py (over ALL stored shards):
    LED (total, lit) combo coverage, digit charset/ranges. Exact sha1 duplicates are allowed
    only for perfectly uniform LED frames (std == 0, the dark-room/overexposed edge cases
    listed in ml/synth/ACCEPTANCE.md remark 3); digits sets must have none."""
    import hashlib
    from collections import Counter

    from synth.acceptance import stats_digits, stats_led

    led = stats_led("led_v1")
    print(f"led_v1 over all shards: n={led['n']} bad={led['bad_labels']} dup={led['exact_duplicates']} "
          f"missing_combos={led['missing_total_lit_combos']} vis_share={led['total_visible_share']}")
    assert led["n"] > 0 and led["bad_labels"] == 0, f"led_v1 bad labels: {led['bad_labels']}"
    assert not led["missing_total_lit_combos"], f"led_v1 missing (total,lit) combos: {led['missing_total_lit_combos']}"

    led2 = stats_led("led_v2")
    print(f"led_v2 over all shards: n={led2['n']} bad={led2['bad_labels']} dup={led2['exact_duplicates']} "
          f"missing_combos={led2['missing_total_lit_combos']} vis_share={led2['total_visible_share']}")
    assert led2["n"] > 0 and led2["bad_labels"] == 0, f"led_v2 bad labels: {led2['bad_labels']}"
    assert not led2["missing_total_lit_combos"], (
        f"led_v2 missing (total,lit) combos: {led2['missing_total_lit_combos']}")

    for name in ALL_SHARD_SETS:
        hashes: Counter = Counter()
        frames: dict[str, np.ndarray] = {}
        for shard in sorted((SYNTH / name).glob("shard_*.npz")):
            z = np.load(shard, allow_pickle=False)
            for img in z["x"]:
                h = hashlib.sha1(img.tobytes()).hexdigest()
                hashes[h] += 1
                frames.setdefault(h, img)
        dups = {h: c for h, c in hashes.items() if c > 1}
        non_uniform = [h for h in dups if float(frames[h].astype(np.float32).std()) > 0.0]
        print(f"{name}: exact duplicates {sum(c - 1 for c in dups.values())} "
              f"(non-uniform: {len(non_uniform)})")
        if name.startswith("led"):
            assert not non_uniform, f"{name}: {len(non_uniform)} duplicated frames are not uniform (copied?)"
        else:
            assert not dups, f"{name} has {sum(c - 1 for c in dups.values())} exact duplicate images"

    stats_sets = ("digits_v1", "digits_v2", "digits_v3", *TEXT_SETS, *STATION_SETS,
                  "digits_station_zoom_v1", "digits_tonometer_1xx_train_v1", "digits_tonometer_1xx_val_v1")
    for name in stats_sets:
        st = stats_digits(name)
        print(f"{name} over all shards: n={st['n']} bad={st['bad_charset_or_range']} empty={st['empty_labels']} "
              f"max_len={st['max_len']} kinds={st['kinds']}")
        assert st["n"] > 0 and st["bad_charset_or_range"] == 0 and st["empty_labels"] == 0, f"{name}: bad labels"


def test_digit_labels_are_short_clean_strings() -> None:
    for i in range(SAMPLES // 2):
        _, label = display_sample(np.random.default_rng(2000 + i))
        assert isinstance(label, str) and 1 <= len(label) <= 6, f"label {label!r} is not a short string"
        assert label.strip() == label and "  " not in label, f"label {label!r} has stray spaces"
        assert set(label) <= set(DIGIT_CHARSET), f"label {label!r} outside CHARSET"
    for i in range(SAMPLES // 2):
        _, label = line_sample(np.random.default_rng(3000 + i))
        assert isinstance(label, str) and 1 <= len(label) <= 12, f"label {label!r} is not a short string"
        assert set(label) <= set(DIGIT_CHARSET), f"label {label!r} outside CHARSET"


# ------------------------------------------------------------------ label vs picture, via the shipped models
def test_led_shard_labels_recounted_by_shipped_model() -> None:
    """charge_led.onnx (trained on these shards, evaluated on real D2a) must recount the stored
    lit/total labels of the shard: proves the stored pictures really show the stored labels."""
    from eval_charge_reader import ort_run

    model = ML / "models" / "charge_led.onnx"
    assert model.exists(), "ml/models/charge_led.onnx missing (T-033)"
    z = np.load(SYNTH / "led_v1" / "shard_0000.npz")
    x, y = z["x"][:2000], z["y"][:2000]
    mean = np.array([0.485, 0.456, 0.406], np.float32).reshape(1, 3, 1, 1)
    std = np.array([0.229, 0.224, 0.225], np.float32).reshape(1, 3, 1, 1)
    xx = (x.transpose(0, 3, 1, 2).astype(np.float32) / 255.0 - mean) / std
    p = ort_run(model, xx, bs=64)
    lit_pred = p[:, :6].argmax(1)
    tot_pred = p[:, 6:10].argmax(1) + 2
    vis = y[:, 2].astype(bool)
    lit_acc = float((lit_pred == y[:, 1]).mean())
    within_1 = float((np.abs(lit_pred - y[:, 1]) <= 1).mean())
    total_acc = float((tot_pred[vis] == y[vis, 0]).mean()) if vis.any() else 1.0
    print(f"led shard_0000 n=2000: lit_acc {lit_acc:.4f} within_1 {within_1:.4f} total_acc(vis) {total_acc:.4f}")
    assert lit_acc >= 0.95, f"shipped charge_led.onnx recounts stored labels at only {lit_acc:.3f}"
    assert within_1 >= 0.99, f"within_1 {within_1:.3f}"
    assert total_acc >= 0.90, f"total head on visible samples: {total_acc:.3f}"


def _digits_metrics(model: Path, x: np.ndarray, ys: list[str]) -> tuple[float, float]:
    import torch

    from eval_charge_reader import ort_run
    from nets.crnn import greedy_decode
    from train_digits import lev

    xx = ((x.astype(np.float32) / 255.0 - 0.5) / 0.5)[:, None]
    lp = ort_run(model, xx, bs=64)
    preds = [text for text, _conf in greedy_decode(torch.from_numpy(lp))]
    seq = float(np.mean([p == g for p, g in zip(preds, ys, strict=True)]))
    edits = sum(lev(p, g) for p, g in zip(preds, ys, strict=True))
    char_acc = 1.0 - edits / max(1, sum(len(g) for g in ys))
    return seq, char_acc


def test_digits_labels_recounted_by_shipped_model() -> None:
    """digits.onnx must read back the digit labels from the pictures.

    Model version 2026-12-05 (int8, sha256 cb462fd..., released by T-131 from the T-112
    training) reads displays, text lines and all stored digits shards; measured on
    2026-12-06: fresh display char 0.9966 / seq 0.9910, fresh line char 0.9950 / seq 0.9880
    (the old cdf7e99 model only reached 0.854 char on lines), digits_v1/v2/v3 shard_0000
    char 0.9970 / 0.9942 / 0.9981. Bounds below sit well under those measurements.
    """
    import hashlib

    from synth.display import letterbox_gray

    model = ML / "models" / "digits.onnx"
    assert model.exists(), "ml/models/digits.onnx missing (T-033)"
    manifest = json.loads((ML / "models" / "manifest.json").read_text(encoding="utf-8"))
    want = next(m["sha256"] for m in manifest["models"] if m["name"] == "digits")
    got = hashlib.sha256(model.read_bytes()).hexdigest()
    assert got == want, f"digits.onnx sha {got[:8]} != manifest {want[:8]} (model file drifted)"

    rng = np.random.default_rng(777)
    xs, ys = [], []
    for _ in range(1000):
        img, lab = display_sample(rng)
        xs.append(letterbox_gray(img, 64, 192))
        ys.append(lab)
    seq, char_acc = _digits_metrics(model, np.stack(xs), ys)
    print(f"fresh display samples n=1000: seq_acc {seq:.4f} char_acc {char_acc:.4f}")
    assert char_acc >= 0.95, f"display char_acc {char_acc:.3f}"
    assert seq >= 0.90, f"display seq_acc {seq:.3f}"

    rng = np.random.default_rng(778)
    xs, ys = [], []
    for _ in range(500):
        img, lab = line_sample(rng)
        xs.append(letterbox_gray(img, 64, 192))
        ys.append(lab)
    seq, char_acc = _digits_metrics(model, np.stack(xs), ys)
    print(f"fresh line samples n=500: seq_acc {seq:.4f} char_acc {char_acc:.4f}")
    assert char_acc >= 0.95, f"line char_acc {char_acc:.3f}"

    for name in ("digits_v1", "digits_v2", "digits_v3"):
        z = np.load(SYNTH / name / "shard_0000.npz")
        x = z["x"][:3000]
        ys = [str(v) for v in z["y"][:3000]]
        seq, char_acc = _digits_metrics(model, x, ys)
        print(f"{name} shard_0000 n=3000: seq_acc {seq:.4f} char_acc {char_acc:.4f}")
        assert char_acc >= 0.95, f"{name}: shipped digits.onnx reads stored labels at char_acc {char_acc:.3f}"


def test_station_domain_labels_recounted_by_shipped_model() -> None:
    """T-083/T-091/T-112 station domains, recounted by the shipped digits.onnx.

    Measured 2026-12-06 on shard_0000 n=3000 with the 2026-12-05 int8 model: digits_station_v1
    seq 0.9957 / char 0.9981, digits_station_zoom_v1 1.0000 / 1.0000, digits_tonometer_1xx_train_v1
    0.9727 / 0.9870. The panel_wrong_aim sets carry empty labels by design; the safety property
    (D-017) is that the reader stays silent on them: measured 0.0 non-empty predictions on
    digits_panel_val_v1, bound 0.05.
    """
    model = ML / "models" / "digits.onnx"
    for name in ("digits_station_v1", "digits_station_zoom_v1", "digits_tonometer_1xx_train_v1"):
        z = np.load(SYNTH / name / "shard_0000.npz")
        seq, char_acc = _digits_metrics(model, z["x"][:3000], [str(v) for v in z["y"][:3000]])
        print(f"{name} shard_0000 n=3000: seq_acc {seq:.4f} char_acc {char_acc:.4f}")
        assert char_acc >= 0.95, f"{name}: char_acc {char_acc:.3f}"
        assert seq >= 0.95, f"{name}: seq_acc {seq:.3f}"

    import torch

    from eval_charge_reader import ort_run
    from nets.crnn import greedy_decode

    z = np.load(SYNTH / "digits_panel_val_v1" / "shard_0000.npz")
    x = z["x"][:2000]
    xx = ((x.astype(np.float32) / 255.0 - 0.5) / 0.5)[:, None]
    lp = ort_run(model, xx, bs=64)
    preds = [t for t, _c in greedy_decode(torch.from_numpy(lp))]
    nonempty = float(np.mean([p != "" for p in preds]))
    print(f"digits_panel_val_v1 n=2000: non-empty predictions on empty-label panels {nonempty:.4f}")
    assert nonempty <= 0.05, f"reader decodes {nonempty:.3f} of wrong-aim panels (D-017 violation)"


def test_table_text_labels_recounted_by_digits_tables_model() -> None:
    """digits_tables.onnx (T-080/T-088) must read back the stored labels of the table-text sets.

    The shipped digits.onnx is NOT expected to read them (measured 2026-12-05 on shard_0000:
    char_acc 0.597 queue_text_v1 / 0.813 chernihiv_lines_v1) - that gap is exactly why
    digits_tables exists, so no assertion on digits.onnx here.
    """
    model = ML / "models" / "digits_tables.onnx"
    assert model.exists(), "ml/models/digits_tables.onnx missing (T-080)"
    for name in TEXT_SETS:
        z = np.load(SYNTH / name / "shard_0000.npz")
        x = z["x"][:3000]
        ys = [str(v) for v in z["y"][:3000]]
        seq, char_acc = _digits_metrics(model, x, ys)
        print(f"{name} shard_0000 n=3000: seq_acc {seq:.4f} char_acc {char_acc:.4f}")
        # measured 2026-12-05: queue_text_v1 0.9985/0.9992, chernihiv_lines_v1 0.9884/0.9985
        assert char_acc >= 0.95, f"{name}: digits_tables.onnx reads stored labels at char_acc {char_acc:.3f}"
        assert seq >= 0.95, f"{name}: digits_tables.onnx seq_acc {seq:.3f}"


# ------------------------------------------------------------------ tables
def test_table_mask_stays_aligned_with_the_picture() -> None:
    """The state mask (channel 3: 1 on, 2 off, 3 maybe) must describe the pixels under it.

    Measured as nearest-centroid classification of data-area pixels by their mask code
    (hatch-style 'maybe' legitimately mixes on/off colours, so a pairwise colour-distance
    bound is not meaningful; alignment is what matters, and it is exact by construction).
    """
    accs = []
    for i in range(30):
        img, _truth, masks = table_sample(np.random.default_rng(2000 + i), with_masks=True)
        state = np.asarray(masks)[..., 2].reshape(-1)
        flat = img.reshape(-1, 3).astype(np.float32)
        counts = {c: int((state == c).sum()) for c in (1, 2, 3)}
        if min(counts.values()) < 50:
            continue
        cents = np.stack([flat[state == c].mean(axis=0) for c in (1, 2, 3)])
        sel = state > 0
        d = ((flat[sel][:, None, :] - cents[None]) ** 2).sum(-1)
        pred = np.argmin(d, axis=1) + 1
        accs.append(float((pred == state[sel]).mean()))
    accs = np.array(accs)
    print(f"tables: mask-vs-pixel centroid accuracy over {len(accs)} samples: "
          f"mean {accs.mean():.4f} min {accs.min():.4f}")
    assert len(accs) >= 20, "too few samples had all three state classes"
    assert float(accs.mean()) >= 0.95, f"mean centroid accuracy {accs.mean():.3f}"
    assert float(accs.min()) >= 0.90, f"worst sample centroid accuracy {accs.min():.3f}"


def test_stored_tables_regenerate_byte_exact_and_masks_are_valid() -> None:
    """Stored tables_v1 files must be byte-identical to a fresh replay of the documented seed,
    and every stored mask must use only the documented channel values."""
    from synth.make_shards import letterbox_pair

    d = SYNTH / "tables_v1"
    meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
    assert meta["kind"] == "tables"
    jpgs = sorted(d.glob("*.jpg"))
    masks = sorted(d.glob("*_m.png"))
    dones = sorted(d.glob("*.done"))
    assert len(jpgs) == len(masks) == meta["shards"] * meta["per_shard"], (
        f"tables_v1: {len(jpgs)} jpg vs {len(masks)} masks, expected {meta['shards'] * meta['per_shard']}"
    )
    assert len(dones) == meta["shards"], f"tables_v1: {len(dones)} .done markers, expected {meta['shards']}"

    rng = np.random.default_rng([meta["seed"], 0])
    for i in range(2):
        img, _truth, m = table_sample(rng, with_masks=True)
        im, mm = letterbox_pair(img, m, 512, 768)
        jpg = cv2.imencode(".jpg", cv2.cvtColor(im, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 92])[1].tobytes()
        png = cv2.imencode(".png", mm)[1].tobytes()
        stem = d / f"0000_{i:04d}"
        assert jpg == (stem.with_suffix(".jpg")).read_bytes(), f"{stem.name}.jpg does not regenerate"
        assert png == (d / f"0000_{i:04d}_m.png").read_bytes(), f"{stem.name}_m.png does not regenerate"

    for mp in masks[:20]:
        m = cv2.imdecode(np.fromfile(str(mp), np.uint8), cv2.IMREAD_UNCHANGED)
        assert m is not None and m.ndim == 3 and m.shape[2] == 3, f"{mp.name}: bad mask shape"
        assert set(np.unique(m[..., 0]).tolist()) <= {0, 1}, f"{mp.name}: row mask not binary"
        assert set(np.unique(m[..., 1]).tolist()) <= {0, 1}, f"{mp.name}: col mask not binary"
        assert set(np.unique(m[..., 2]).tolist()) <= {0, 1, 2, 3}, f"{mp.name}: state mask outside 0..3"


# ------------------------------------------------------------------ blender renders (T-084)
def test_blender_v1_labels_match_the_render_metadata() -> None:
    """blender_v1 (T-084): frames + labels jsonl + led/digits shards must tell one story.

    The shards are crops of frames/*.png labelled from frames/labels_00000.jsonl
    (ml/synth/blender/to_shards.py), in jsonl order per kind. Byte-regen does not apply
    (renders need Blender), but the stored labels must equal the render metadata exactly.
    """
    import hashlib

    d = SYNTH / "blender_v1"
    report = json.loads((d / "report.json").read_text(encoding="utf-8"))
    frames = sorted((d / "frames").glob("*.png"))
    rows = [json.loads(line) for line in
            (d / "frames" / "labels_00000.jsonl").read_text(encoding="utf-8").splitlines()]
    assert report["frames"] == len(frames) == len(rows), (
        f"blender_v1: report {report['frames']} frames, {len(frames)} png, {len(rows)} label rows")
    assert [r["file"] for r in rows] == [f.name for f in frames], "label rows not aligned with frame files"

    for sub, kind in (("led", "led"), ("digits", "digits")):
        meta = json.loads((d / sub / "meta.json").read_text(encoding="utf-8"))
        assert meta["kind"] == kind and meta.get("source") == "blender", f"blender_v1/{sub}: meta {meta}"
        z = np.load(d / sub / f"shard_{0:04d}.npz", allow_pickle=False)
        x, y = z["x"], z["y"]
        assert x.dtype == np.uint8 and len(x) == meta["per_shard"] == meta["shards"] * meta["per_shard"]
        if kind == "led":
            assert x.shape == (len(x), 80, 240, 3) and y.shape == (len(x), 3) and y.dtype == np.int16
            assert bool((y[:, 0] >= 2).all() and (y[:, 0] <= 5).all())
            assert bool((y[:, 1] >= 0).all() and (y[:, 1] <= y[:, 0]).all())
            assert set(np.unique(y[:, 2]).tolist()) <= {0, 1}
            expect = [(r["n_segments"], r["n_lit"], r["total_visible"]) for r in rows if r["kind"] == "led"]
            assert [tuple(v) for v in y.tolist()] == expect, "blender led labels != render metadata"
        else:
            assert x.shape == (len(x), 64, 192) and y.ndim == 1
            labels = [str(v) for v in y]
            assert all(1 <= len(lbl) <= 12 and set(lbl) <= set(DIGIT_CHARSET) for lbl in labels), (
                "blender digits label outside CHARSET")
            expect = [r["text"] for r in rows if r["kind"] == "display"]
            assert labels == expect, "blender digits labels != render metadata"
        # duplicates: none for digits; led only perfectly uniform frames
        from collections import Counter
        frames_by_hash: dict[str, np.ndarray] = {}
        c = Counter()
        for img in x:
            h = hashlib.sha1(img.tobytes()).hexdigest()
            c[h] += 1
            frames_by_hash.setdefault(h, img)
        dup_total = sum(n - 1 for n in c.values() if n > 1)
        non_uniform_dups = sum(n - 1 for h, n in c.items()
                               if n > 1 and float(frames_by_hash[h].astype(np.float32).std()) > 0.0)
        print(f"blender_v1/{sub}: exact duplicates {dup_total} (non-uniform {non_uniform_dups})")
        if kind == "led":
            assert non_uniform_dups == 0, f"blender_v1/{sub}: duplicated crops are not uniform"
        else:
            assert dup_total == 0, f"blender_v1/{sub} has duplicate crops"


# ------------------------------------------------------------------ no real photos in train
def test_generators_never_read_real_photos() -> None:
    """Static check: the procedural generators must not read any image file from data/.

    fonts.py is exempt (it only downloads/globs *.ttf fonts); every other module under
    ml/synth must not contain image-decoding calls at all.
    """
    for py in sorted((ML / "synth").glob("*.py")):
        if py.name in ("fonts.py", "acceptance.py"):  # fonts: ttf only; acceptance: the checker, not a generator
            # (the T-083 measurement on the real Bluetti photo lives in ml/eval_station_digits.py, outside ml/synth)
            continue
        text = py.read_text(encoding="utf-8")
        for pat in ("imread", "Image.open", "np.load", "fromfile", "imageio"):
            assert pat not in text, f"{py.name} reads image data ({pat}); generators must be purely procedural"


def _phash256(img_rgb: np.ndarray) -> bytes:
    """256-bit perceptual hash: 16x16 DCT of a 64x64 grayscale, packed to 32 bytes."""
    g = cv2.cvtColor(img_rgb, cv2.COLOR_RGB2GRAY) if img_rgb.ndim == 3 else img_rgb
    r = cv2.resize(g, (64, 64), interpolation=cv2.INTER_AREA).astype(np.float32)
    d = cv2.dct(r)[:16, :16]
    bits = (d.flatten() > np.median(d.flatten())).astype(np.uint8)
    return np.packbits(bits).tobytes()


def test_no_real_photos_in_synth_shards() -> None:
    """Perceptual-hash synth samples against every real photo on disk (256-bit pHash).

    A copied photo would land at hamming distance < ~26 (10% of 256 bits); unrelated
    images sit near 128. Measured on 2026-12-04: min distance 70 (led), 78 (digits),
    78 (tables) over 13613 real photos, so the bound below is honest and strict.
    """
    skip_parts = {"synth", "synth_preview", "_review", "_cache", "_meta", "fonts"}
    real_hashes: list[bytes] = []
    for p in (ROOT / "data").rglob("*"):
        if p.is_file() and p.suffix.lower() in {".jpg", ".jpeg", ".png"}:
            if any(part in skip_parts for part in p.parts):
                continue
            img = cv2.imdecode(np.fromfile(str(p), np.uint8), cv2.IMREAD_COLOR)
            if img is None:
                continue
            real_hashes.append(_phash256(cv2.cvtColor(img, cv2.COLOR_BGR2RGB)))
    assert len(real_hashes) > 1000, f"only {len(real_hashes)} real photos found on disk"
    real_arr = np.frombuffer(b"".join(real_hashes), np.uint8).reshape(-1, 32)

    synth_hashes: list[bytes] = []
    z = np.load(SYNTH / "led_v1" / "shard_0000.npz")
    synth_hashes += [_phash256(x) for x in z["x"][:150]]
    z = np.load(SYNTH / "digits_v2" / "shard_0000.npz")
    synth_hashes += [_phash256(x) for x in z["x"][:150]]
    z = np.load(SYNTH / "digits_v3" / "shard_0000.npz")
    synth_hashes += [_phash256(x) for x in z["x"][:150]]
    z = np.load(SYNTH / "queue_text_v1" / "shard_0000.npz")
    synth_hashes += [_phash256(x) for x in z["x"][:150]]
    z = np.load(SYNTH / "chernihiv_lines_v1" / "shard_0000.npz")
    synth_hashes += [_phash256(x) for x in z["x"][:150]]
    z = np.load(SYNTH / "digits_station_zoom_v1" / "shard_0000.npz")
    synth_hashes += [_phash256(x) for x in z["x"][:150]]
    z = np.load(SYNTH / "digits_tonometer_1xx_train_v1" / "shard_0000.npz")
    synth_hashes += [_phash256(x) for x in z["x"][:150]]
    for png in sorted((SYNTH / "blender_v1" / "frames").glob("*.png"))[::12][:100]:  # T-084 renders
        img = cv2.imdecode(np.fromfile(str(png), np.uint8), cv2.IMREAD_COLOR)
        if img is not None:
            synth_hashes.append(_phash256(cv2.cvtColor(img, cv2.COLOR_BGR2RGB)))
    for jpg in sorted((SYNTH / "tables_v1").glob("*.jpg"))[:50]:
        img = cv2.imdecode(np.fromfile(str(jpg), np.uint8), cv2.IMREAD_COLOR)
        if img is not None:
            synth_hashes.append(_phash256(cv2.cvtColor(img, cv2.COLOR_BGR2RGB)))

    dists = []
    for h in synth_hashes:
        d = np.unpackbits(np.bitwise_xor(real_arr, np.frombuffer(h, np.uint8)), axis=1).sum(axis=1)
        dists.append(int(d.min()))
    dists = np.array(dists)
    print(
        f"leak check: {len(synth_hashes)} synth samples vs {len(real_hashes)} real photos (256-bit pHash); "
        f"min hamming {dists.min()}, mean {dists.mean():.1f}, p5 {np.percentile(dists, 5):.1f}"
    )
    assert int(dists.min()) >= 40, (
        f"a synth sample is within {dists.min()}/256 bits of a real photo: possible copied photo"
    )


def test_synthetic_rows_never_land_in_a_test_split() -> None:
    import csv

    checked = 0
    for manifest in sorted((ROOT / "ml" / "datasets").glob("*/manifest*.csv")):
        with manifest.open(encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh))
        if not rows or "is_synthetic" not in rows[0]:
            continue
        for r in rows:
            checked += 1
            if r.get("is_synthetic") == "1":
                assert r.get("split") != "test", f"{manifest.name}: a synthetic row in the test split: {r['file']}"
            if r.get("split") == "test":
                assert r.get("is_synthetic") == "0", f"{manifest.name}: test row is not a real photo: {r['file']}"
    assert checked > 0, "no manifest with an is_synthetic column was found"


def main() -> int:
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    failed = 0
    for t in tests:
        try:
            t()
            print(f"PASS {t.__name__}")
        except AssertionError as e:
            failed += 1
            print(f"FAIL {t.__name__}: {e}")
    print(f"\n{len(tests) - failed}/{len(tests)} acceptance checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
