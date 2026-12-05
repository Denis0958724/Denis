"""Tests for the fallback inference endpoints /v1/infer/* (server/infer.py, T-035).

The stub models in fixtures/infer/ are constant-output graphs (make_fixtures.py): they carry
no real weights but exercise the whole path - upload limits, decoding, preprocessing,
onnxruntime session, postprocessing and the response shapes of docs/CONTRACTS.md section 5.
The preprocessing test mirrors app/src/ml/preprocess.ts (the client is the contract) and
checks the server implementation against it.
"""

from __future__ import annotations

import base64
import io
import json
import math
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from server.config import Settings
from server.infer import Recognizer, _ctc_greedy, _led_percent, _parse_percent, reset_recognizer
from server.main import create_app
from server.storage import Storage

pytest.importorskip("numpy", reason="server/requirements-infer.txt")
pytest.importorskip("PIL", reason="server/requirements-infer.txt")

import numpy as np  # noqa: E402

FIXTURES = Path(__file__).parent / "fixtures" / "infer"


def png_bytes(width: int = 300, height: int = 200, color: tuple[int, int, int] = (10, 200, 30)) -> bytes:
    from PIL import Image

    buf = io.BytesIO()
    Image.new("RGB", (width, height), color).save(buf, "PNG")
    return buf.getvalue()


@pytest.fixture
def infer_client(
    monkeypatch: pytest.MonkeyPatch, storage: Storage, request: pytest.FixtureRequest
) -> Iterator[TestClient]:
    """App with SVITLO_MODELS_DIR pointed at one of the stub sets (display, led, none)."""
    monkeypatch.setenv("SVITLO_MODELS_DIR", str(FIXTURES / str(request.param)))
    reset_recognizer()
    app = create_app(Settings(scheduler_enabled=False), storage=storage)
    with TestClient(app) as test_client:
        yield test_client
    reset_recognizer()


def post_image(client: TestClient, path: str, data: bytes, name: str = "photo.png", **form: str) -> Any:
    return client.post(path, files={"file": (name, data, "image/png")}, data=form or None)


@pytest.mark.parametrize("infer_client", ["display"], indirect=True)
class TestDeviceEndpoint:
    def test_stub_model_answers_with_the_contract_shape(self, infer_client: TestClient) -> None:
        res = post_image(infer_client, "/v1/infer/device", png_bytes())
        assert res.status_code == 200
        body = res.json()
        assert set(body) == {"result", "updated_at"}
        result = body["result"]
        assert result["kind"] == "powerbank"
        assert result["accepted"] is True
        assert result["confidence"] == pytest.approx(0.9943, abs=1e-3)
        # the stub logits are distinct, so the top3 order is deterministic
        assert [t["kind"] for t in result["top3"]] == ["powerbank", "power_station", "laptop"]
        assert len(result["top3"]) == 3

    def test_empty_upload_answers_image_size(self, infer_client: TestClient) -> None:
        res = post_image(infer_client, "/v1/infer/device", b"")
        assert res.status_code == 400
        assert res.json()["error"]["code"] == "image_size"

    def test_garbage_upload_answers_image_decode(self, infer_client: TestClient) -> None:
        res = post_image(infer_client, "/v1/infer/device", b"this is not an image at all")
        assert res.status_code == 400
        assert res.json()["error"]["code"] == "image_decode"

    def test_without_dependencies_the_endpoint_answers_503(
        self, monkeypatch: pytest.MonkeyPatch, infer_client: TestClient
    ) -> None:
        data = png_bytes()  # generated before PIL is blocked
        # sys.modules[name] = None makes `import numpy` raise ImportError: the real code path
        # of a base install without server/requirements-infer.txt.
        monkeypatch.setitem(sys.modules, "numpy", None)
        monkeypatch.setitem(sys.modules, "PIL", None)
        res = post_image(infer_client, "/v1/infer/device", data)
        assert res.status_code == 503
        assert res.json()["error"]["code"] == "infer_not_configured"


@pytest.mark.parametrize("infer_client", ["display"], indirect=True)
class TestChargeDisplay:
    def test_exact_percent_from_the_display(self, infer_client: TestClient) -> None:
        res = post_image(infer_client, "/v1/infer/charge", png_bytes())
        assert res.status_code == 200
        body = res.json()
        assert set(body) == {"result", "updated_at"}
        result = body["result"]
        assert result["mode"] == "display"
        assert result["percent"] == {"value": 75, "min": 75, "max": 75}
        assert result["confidence"] == pytest.approx(0.999, abs=1e-3)

    def test_known_total_out_of_range(self, infer_client: TestClient) -> None:
        res = post_image(infer_client, "/v1/infer/charge", png_bytes(), known_total="0")
        assert res.status_code == 422
        assert res.json()["error"]["code"] == "invalid_request"

    def test_schedule_image_model_is_missing_until_t034(self, infer_client: TestClient) -> None:
        res = post_image(infer_client, "/v1/infer/schedule-image", png_bytes())
        assert res.status_code == 503
        assert res.json()["error"]["code"] == "model_missing"


class TestScheduleSeg:
    """The wired schedule parser (T-034c): the answer shape is CONTRACTS 5."""

    @pytest.mark.parametrize("models_fixture", ["seg", "seg_tables"])
    def test_returns_days_confidence_and_notes(self, monkeypatch: pytest.MonkeyPatch, storage: Storage,
                                               models_fixture: str) -> None:
        cv2 = pytest.importorskip("cv2", reason="server/requirements-infer.txt")
        del cv2
        pytest.importorskip("onnxruntime", reason="server/requirements-infer.txt")
        # "seg" ships the display reader only, "seg_tables" the table-tuned one (T-080): the
        # schedule endpoint accepts either, because that is what the parser falls back to.
        monkeypatch.setenv("SVITLO_MODELS_DIR", str(FIXTURES / models_fixture))
        sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "ml"))
        import schedparse.pipeline as pipeline
        from schedparse.parse import ParseResult

        def fake_parse(img_rgb, models_dir):
            res = ParseResult()
            res.queues["1.1"] = ["on"] * 48
            res.confidence["1.1"] = [0.9] * 48
            res.notes.append("clusters=2")
            return res

        monkeypatch.setattr(pipeline, "parse_schedule_photo", fake_parse)
        reset_recognizer()
        app = create_app(Settings(scheduler_enabled=False), storage=storage)
        with TestClient(app) as client:
            res = post_image(client, "/v1/infer/schedule-image", png_bytes())
        reset_recognizer()
        assert res.status_code == 200
        body = res.json()
        assert set(body) == {"result", "updated_at"}
        out = body["result"]
        assert set(out) == {"days", "region", "provider", "date", "cell_confidence_min", "notes"}
        assert out["cell_confidence_min"] == 0.9
        assert out["region"] is None  # a photo does not know the region - the client fills it
        assert out["provider"] is None
        assert "date_from_fetch" in out["notes"]  # the stub carried no date
        assert len(out["days"]) == 1
        day = out["days"][0]
        assert day["kind"] == "photo"
        assert day["queue"] == "1.1"
        assert day["slots"] == [{"start": "00:00", "end": "24:00", "state": "on"}]
        assert "region" not in day

    @pytest.mark.parametrize(("read", "kept"), [("2026-12-04", True), ("2025-11-22", True), ("2023-12-03", False)])
    def test_a_date_with_a_misread_year_is_not_believed(self, monkeypatch: pytest.MonkeyPatch, storage: Storage,
                                                        read: str, kept: bool) -> None:
        """T-115: "03.12.2026" read as "3.12.23" gave 2023-12-03, and the app saved it silently.

        A year more than one year away from the request is dropped: the request date is used, the
        notes say why (date_implausible, date_from_fetch) and the misread text is not shown.
        """
        pytest.importorskip("cv2", reason="server/requirements-infer.txt")
        pytest.importorskip("onnxruntime", reason="server/requirements-infer.txt")
        monkeypatch.setenv("SVITLO_MODELS_DIR", str(FIXTURES / "seg"))
        sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "ml"))
        import schedparse.pipeline as pipeline
        from schedparse.parse import ParseResult

        from server import infer

        def fake_parse(img_rgb, models_dir):
            res = ParseResult()
            res.queues["1.1"] = ["on"] * 48
            res.confidence["1.1"] = [0.9] * 48
            res.date = read
            res.notes.append(f"date_from_text={read}")
            return res

        monkeypatch.setattr(pipeline, "parse_schedule_photo", fake_parse)
        monkeypatch.setattr(infer, "_now_iso", lambda: "2026-12-05T10:00:00+02:00")
        reset_recognizer()
        app = create_app(Settings(scheduler_enabled=False), storage=storage)
        with TestClient(app) as client:
            res = post_image(client, "/v1/infer/schedule-image", png_bytes())
        reset_recognizer()
        assert res.status_code == 200
        out = res.json()["result"]
        if kept:
            assert out["date"] == read
            assert out["days"][0]["date"] == read
            assert f"date_from_text={read}" in out["notes"]
            assert "date_implausible" not in out["notes"]
            assert "date_from_fetch" not in out["notes"]
        else:
            assert out["date"] == "2026-12-05"  # the request date
            assert out["days"][0]["date"] == "2026-12-05"
            assert "date_implausible" in out["notes"]
            assert "date_from_fetch" in out["notes"]
            assert not any(n.startswith("date_from_text=") for n in out["notes"])

    def test_answers_503_when_the_parser_deps_are_missing(self, monkeypatch: pytest.MonkeyPatch,
                                                          storage: Storage) -> None:
        monkeypatch.setenv("SVITLO_MODELS_DIR", str(FIXTURES / "seg"))
        sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "ml"))
        import builtins

        real_import = builtins.__import__

        def blocked(name, *args, **kwargs):
            if name.startswith("schedparse"):
                raise ImportError("schedparse blocked for the test")
            return real_import(name, *args, **kwargs)

        monkeypatch.setattr(builtins, "__import__", blocked)
        reset_recognizer()
        app = create_app(Settings(scheduler_enabled=False), storage=storage)
        with TestClient(app) as client:
            res = post_image(client, "/v1/infer/schedule-image", png_bytes())
        reset_recognizer()
        assert res.status_code == 503
        assert res.json()["error"]["code"] == "infer_not_configured"


@pytest.mark.parametrize("infer_client", ["led"], indirect=True)
class TestChargeLed:
    def test_led_strip_when_the_display_gives_nothing(self, infer_client: TestClient) -> None:
        res = post_image(infer_client, "/v1/infer/charge", png_bytes())
        assert res.status_code == 200
        result = res.json()["result"]
        assert result["mode"] == "led"
        assert result["segments"] == {"total": 4, "lit": 3}
        # app/src/ml/decode.ts ledPercent(3, 4): 50..75 %, middle rounded to 5 -> 65 (Math.round(12.5) = 13)
        assert result["percent"] == {"value": 65, "min": 50, "max": 75}

    def test_known_total_from_the_device_profile_wins(self, infer_client: TestClient) -> None:
        res = post_image(infer_client, "/v1/infer/charge", png_bytes(), known_total="5")
        assert res.status_code == 200
        result = res.json()["result"]
        assert result["segments"] == {"total": 5, "lit": 3}
        assert result["percent"] == {"value": 50, "min": 40, "max": 60}

    def test_lit_more_than_known_total_returns_null(self, infer_client: TestClient) -> None:
        res = post_image(infer_client, "/v1/infer/charge", png_bytes(), known_total="2")
        assert res.status_code == 200
        assert res.json()["result"] is None


@pytest.mark.parametrize("infer_client", ["none"], indirect=True)
class TestChargeUnsure:
    def test_low_confidence_returns_null_for_manual_input(self, infer_client: TestClient) -> None:
        res = post_image(infer_client, "/v1/infer/charge", png_bytes())
        assert res.status_code == 200
        assert res.json()["result"] is None


def test_led_percent_matches_the_client_rounding() -> None:
    # JavaScript Math.round rounds 0.5 up; Python round() would give 60 instead of 65.
    assert _led_percent(3, 4) == {"value": 65, "min": 50, "max": 75}
    assert _led_percent(1, 8) == {"value": 5, "min": 0, "max": 13}
    assert _led_percent(4, 4) == {"value": 90, "min": 75, "max": 100}
    assert _led_percent(0, 4) == {"value": 0, "min": 0, "max": 5}
    assert _led_percent(7, 4) == {"value": 90, "min": 75, "max": 100}


def test_parse_percent_matches_the_client() -> None:
    assert _parse_percent("75%") == 75
    assert _parse_percent("75") == 75
    assert _parse_percent("0") == 0
    assert _parse_percent("100") == 100
    assert _parse_percent("075") is None
    assert _parse_percent("00") is None
    assert _parse_percent("101") is None
    assert _parse_percent("12.5%") is None
    assert _parse_percent("") is None


def test_ctc_greedy_reads_the_stub_sequence() -> None:
    # "75" + "%": blank, 7, blank, 5, blank, %, blank, blank (charset 0123456789%.:-)
    active = [0, 8, 0, 6, 0, 11, 0, 0]
    logprobs = np.stack(
        [np.where(np.arange(15) == a, np.log(0.999), np.log(0.0005)).astype(np.float32) for a in active]
    )
    text, conf = _ctc_greedy(np, logprobs, "0123456789%.:-")
    assert text == "75%"
    assert conf == pytest.approx(0.999, abs=1e-3)

    blank_only = np.stack(
        [np.where(np.arange(15) == 0, np.log(0.999), np.log(0.0005)).astype(np.float32) for _ in range(4)]
    )
    assert _ctc_greedy(np, blank_only, "0123456789%.:-") == ("", 0.0)

class TestPreprocessingMatchesTheClient:
    """server/infer.py must produce the tensors app/src/ml/preprocess.ts produces."""

    @staticmethod
    def rnd(values: Any) -> Any:
        """JavaScript Math.round (12.5 -> 13), not Python round() (12)."""
        return np.floor(values + 0.5)

    @staticmethod
    def rnd_half_up(x: float) -> int:
        return math.floor(x + 0.5)

    @classmethod
    def ts_resize(cls, src: np.ndarray, dw: int, dh: int) -> np.ndarray:
        """The resize of app/src/ml/preprocess.ts: area average when shrinking, bilinear otherwise."""
        sh, sw, ch = src.shape
        out = np.zeros((dh, dw, ch), np.float64)
        sx, sy = sw / dw, sh / dh
        if sx >= 1 and sy >= 1:
            for y in range(dh):
                fy0, fy1 = y * sy, (y + 1) * sy
                for x in range(dw):
                    fx0, fx1 = x * sx, (x + 1) * sx
                    ys = np.arange(max(0, int(np.floor(fy0))), min(sh, int(np.ceil(fy1))))
                    xs = np.arange(max(0, int(np.floor(fx0))), min(sw, int(np.ceil(fx1))))
                    wy = np.clip(np.minimum(ys + 1, fy1) - np.maximum(ys, fy0), 0, None)
                    wx = np.clip(np.minimum(xs + 1, fx1) - np.maximum(xs, fx0), 0, None)
                    patch = src[np.ix_(ys, xs)].astype(np.float64)
                    weights = np.outer(wy, wx)
                    out[y, x] = (patch * weights[..., None]).sum((0, 1)) / weights.sum()
            return cls.rnd(out)
        ys = np.clip((np.arange(dh) + 0.5) * sy - 0.5, 0, sh - 1)
        xs = np.clip((np.arange(dw) + 0.5) * sx - 0.5, 0, sw - 1)
        y0, x0 = np.floor(ys).astype(int), np.floor(xs).astype(int)
        y1, x1 = np.minimum(y0 + 1, sh - 1), np.minimum(x0 + 1, sw - 1)
        ty, tx = (ys - y0)[:, None, None], (xs - x0)[None, :, None]
        # float64 before subtraction: uint8 would wrap on falling edges, the client's
        # Uint8Array reads are plain numbers
        a = src[np.ix_(y0, x0)].astype(np.float64)
        b = src[np.ix_(y0, x1)].astype(np.float64)
        c = src[np.ix_(y1, x0)].astype(np.float64)
        d = src[np.ix_(y1, x1)].astype(np.float64)
        top = a + (b - a) * tx
        bot = c + (d - c) * tx
        return cls.rnd(top + (bot - top) * ty)

    @classmethod
    def ts_letterbox(cls, src: np.ndarray, out_h: int, out_w: int) -> np.ndarray:
        h, w = src.shape[:2]
        s = min(out_h / h, out_w / w)
        nh, nw = max(1, cls.rnd_half_up(h * s)), max(1, cls.rnd_half_up(w * s))
        r = cls.ts_resize(src, nw, nh).astype(np.uint8)
        border = np.concatenate([r[0], r[-1], r[:, 0], r[:, -1]])
        expected = np.empty((out_h, out_w, src.shape[2]), np.uint8)
        expected[:] = np.median(border, axis=0).astype(np.uint8)
        top, left = (out_h - nh) // 2, (out_w - nw) // 2
        expected[top : top + nh, left : left + nw] = r
        return expected

    @pytest.mark.parametrize(
        ("width", "height", "out_h", "out_w"),
        # (10, 4) -> (5, 20) hits w * s = 12.5: Math.round gives 13, Python round() would give 12
        [(300, 200, 64, 64), (30, 20, 64, 192), (97, 53, 64, 64), (800, 1200, 192, 64), (10, 4, 5, 20)],
    )
    def test_letterbox_equals_the_client_algorithm(self, width: int, height: int, out_h: int, out_w: int) -> None:
        rng = np.random.default_rng(20261203)
        src = rng.integers(0, 256, (height, width, 3), dtype=np.uint8)
        rec = Recognizer()
        got = rec._letterbox(np, src, out_h, out_w)  # noqa: SLF001 - pins the private contract
        expected = self.ts_letterbox(src, out_h, out_w)
        assert np.array_equal(got, expected)

    def test_gray_and_center_crop_equal_the_client_algorithm(self) -> None:
        rng = np.random.default_rng(7)
        src = rng.integers(0, 256, (150, 230, 3), dtype=np.uint8)
        rec = Recognizer()
        gray = rec._to_gray(np, src)  # noqa: SLF001
        expected_gray = self.rnd(0.299 * src[:, :, 0] + 0.587 * src[:, :, 1] + 0.114 * src[:, :, 2]).astype(np.uint8)
        assert np.array_equal(gray, expected_gray)
        crop = rec._center_crop_rgb(np, src, 64)  # noqa: SLF001
        h, w = src.shape[:2]
        s = 64 / min(h, w)
        nw, nh = max(64, self.rnd_half_up(w * s)), max(64, self.rnd_half_up(h * s))
        resized = self.ts_resize(src, nw, nh).astype(np.uint8)
        top, left = self.rnd_half_up((nh - 64) / 2), self.rnd_half_up((nw - 64) / 2)
        assert np.array_equal(crop, resized[top : top + 64, left : left + 64])

    def test_golden_buffers_from_the_client_suite(self) -> None:
        """The same smooth-pattern comparison the client test runs against the Python reference
        (app/src/ml/__tests__/preprocess.test.ts, fixtures/preprocess_golden.json), with the
        same mean-abs-diff tolerances. Proves the server stays inside the client contract."""
        golden_path = (
            Path(__file__).parents[2] / "app" / "src" / "ml" / "__tests__" / "fixtures" / "preprocess_golden.json"
        )
        if not golden_path.exists():  # pragma: no cover - the client fixtures are committed
            pytest.skip("preprocess_golden.json not found")
        golden = json.loads(golden_path.read_text(encoding="utf-8"))

        def make(w: int, h: int) -> Any:
            xs = np.arange(w)[None, :, None]
            ys = np.arange(h)[:, None, None]
            r = np.broadcast_to(self.rnd(xs * 255.0 / (w - 1)), (h, w, 1))
            g = np.broadcast_to(self.rnd(ys * 255.0 / (h - 1)), (h, w, 1))
            b = self.rnd(128 + 100 * np.sin(xs / 7) * np.cos(ys / 5))
            return np.concatenate([r, g, b], axis=2).astype(np.uint8)

        def mean_abs_diff(a: Any, b: Any) -> float:
            assert a.size == b.size
            return float(np.abs(a.astype(int) - b.astype(int)).mean())

        rec = Recognizer()
        for case in golden.values():
            rgb = make(case["w"], case["h"])
            gray = rec._letterbox(np, rec._to_gray(np, rgb), 64, 192)  # noqa: SLF001
            assert (
                mean_abs_diff(gray, np.frombuffer(base64.b64decode(case["gray64x192"]), np.uint8).reshape(64, 192))
                < 1.5
            )
            rgb_box = rec._letterbox(np, rgb, 40, 120)  # noqa: SLF001
            assert (
                mean_abs_diff(
                    rgb_box, np.frombuffer(base64.b64decode(case["rgb40x120"]), np.uint8).reshape(40, 120, 3)
                )
                < 1.5
            )
            crop = rec._center_crop_rgb(np, rgb, 64)  # noqa: SLF001
            assert (
                mean_abs_diff(crop, np.frombuffer(base64.b64decode(case["crop64"]), np.uint8).reshape(64, 64, 3))
                < 2.5
            )

    def test_device_tensor_shape_and_normalisation(self) -> None:
        src = np.full((300, 200, 3), 200, np.uint8)
        rec = Recognizer()
        x = rec._device_tensor(np, src, 224)  # noqa: SLF001
        assert x.shape == (1, 3, 224, 224)
        # pixel 200/255 normalised with the ImageNet constants; every pixel is equal here
        expected = (200 / 255 - 0.485) / 0.229
        assert x[0, 0, 0, 0] == pytest.approx(expected, abs=1e-4)


class TestOversizedUploadDoesNotBlock:
    """Review of T-035 (opencode-b6k2): a 2000x1500 upload kept the event loop busy for minutes."""

    def test_endpoints_run_in_the_threadpool(self) -> None:
        import inspect

        from server import infer

        for handler in (infer.infer_device, infer.infer_charge, infer.infer_schedule_image):
            assert not inspect.iscoroutinefunction(handler), handler.__name__

    @pytest.mark.parametrize("infer_client", ["display"], indirect=True)
    def test_oversized_upload_is_capped_quickly(self, infer_client: TestClient) -> None:
        import time

        from PIL import Image

        rng = np.random.default_rng(0)
        buf = io.BytesIO()
        Image.fromarray(rng.integers(0, 255, (2000, 1500, 3), dtype=np.uint8)).save(buf, "JPEG", quality=70)
        assert len(buf.getvalue()) < 12 * 1024 * 1024
        started = time.perf_counter()
        res = post_image(infer_client, "/v1/infer/charge", buf.getvalue(), name="big.jpg")
        elapsed = time.perf_counter() - started
        assert res.status_code == 200
        assert elapsed < 20, f"/v1/infer/charge took {elapsed:.1f} s on a 2000x1500 upload"

    def test_area_resize_equals_the_dense_client_weights(self) -> None:
        """The prefix-sum area resize gives the client's partial-weight average (preprocess.ts)."""
        from server.infer import _area_resize

        def dense(n_out: int, n_in: int) -> np.ndarray:  # the client's weights, written out
            scale = n_in / n_out
            w = np.zeros((n_out, n_in))
            for j in range(n_out):
                lo, hi = j * scale, (j + 1) * scale
                for i in range(math.floor(lo), min(n_in, math.ceil(hi))):
                    w[j, i] = max(0.0, min(i + 1, hi) - max(i, lo))
                w[j] /= w[j].sum()
            return w

        rng = np.random.default_rng(1)
        for sh, sw, dh, dw in [(90, 150, 38, 64), (37, 41, 37, 13), (200, 7, 3, 7), (1000, 3, 999, 1)]:
            src = rng.integers(0, 255, (sh, sw, 3), dtype=np.uint8)
            expected = np.einsum("yi,ixc,wx->ywc", dense(dh, sh), src.astype(float), dense(dw, sw))
            assert np.abs(_area_resize(np, src, dw, dh) - expected).max() < 1e-9

    def test_cap_keeps_aspect_and_rounds_like_the_client(self, monkeypatch: pytest.MonkeyPatch) -> None:
        from PIL import Image

        from server import infer

        monkeypatch.setattr(infer, "MAX_SIDE", 64)
        src = np.random.default_rng(2).integers(0, 255, (90, 150, 3), dtype=np.uint8)
        assert Recognizer()._decoded(Image.fromarray(src), np).shape == (38, 64, 3)  # 38.4 -> 38
