"""Label contract of the Blender renders (T-084 review by deepseek-m4q7).

total_visible says whether the number of segments can be read from the picture: all lit - yes,
dark room with unlit segments - no. The rule lives in synth/blender/labels.py and is shared with
render_charge.py; the second test checks the rendered set itself when it is on this machine
(data/ is not in git).
"""
from __future__ import annotations

import json
import unittest

from common.utils import ROOT
from synth.blender.labels import relabel_row, total_visible

FRAMES = ROOT / "data" / "synth" / "blender_v1" / "frames"


class TotalVisibleRule(unittest.TestCase):
    def test_rule(self) -> None:
        self.assertEqual(total_visible(4, 4, "dark", 0.02), 1)  # all lit: every segment glows
        self.assertEqual(total_visible(3, 3, "flashlight", 0.02), 1)
        self.assertEqual(total_visible(1, 2, "dark", 0.25), 0)  # unlit segments lit by nothing
        self.assertEqual(total_visible(0, 3, "day", 0.02), 1)
        self.assertEqual(total_visible(1, 4, "flashlight", 0.05), 0)  # nearly black under the torch
        self.assertEqual(total_visible(1, 4, "flashlight", 0.2), 1)
        with self.assertRaises(ValueError):
            total_visible(1, 4, "flashlight", None)

    def test_relabel_keeps_recorded_flashlight_verdict(self) -> None:
        row = {"kind": "led", "n_lit": 1, "n_segments": 4, "lighting": "flashlight", "total_visible": 0}
        self.assertEqual(relabel_row(row)["total_visible"], 0)
        self.assertEqual(relabel_row({**row, "n_lit": 4})["total_visible"], 1)
        self.assertEqual(relabel_row({**row, "lighting": "dark", "total_visible": 1})["total_visible"], 0)
        display = {"kind": "display", "text": "85%"}
        self.assertEqual(relabel_row(display), display)


@unittest.skipUnless(FRAMES.exists(), "blender_v1 renders are not on this machine")
class RenderedSetContract(unittest.TestCase):
    def test_labels_follow_the_contract(self) -> None:
        rows = []
        for f in sorted(FRAMES.glob("labels_*.jsonl")):
            rows += [json.loads(line) for line in f.read_text(encoding="utf-8").splitlines() if line.strip()]
        self.assertTrue(rows)
        self.assertEqual(len({r["index"] for r in rows}), len(rows))
        for r in rows:
            if r["kind"] != "led":
                self.assertIn("text", r)
                continue
            self.assertTrue(0 <= r["n_lit"] <= r["n_segments"] <= 5, r["index"])
            if r["n_lit"] >= r["n_segments"]:
                self.assertEqual(r["total_visible"], 1, r["index"])
            elif r["lighting"] == "dark":
                self.assertEqual(r["total_visible"], 0, r["index"])


if __name__ == "__main__":
    unittest.main()
