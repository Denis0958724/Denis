"""Tests for the search rules and helpers of the image-hunter scripts (stdlib unittest, no network).

    ml/.venv/Scripts/python.exe -I -X utf8 -m unittest discover -s ml/datasets/scraping -p "test_*.py"
"""
from __future__ import annotations

import io
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import cc_recap  # noqa: E402
import yfcc  # noqa: E402
from _common import ROBOT_TOKENS, crop_box, license_code, split_for_group  # noqa: E402


class YfccRules(unittest.TestCase):
    """Flickr titles, tags and descriptions (short, often lowercase tag lists)."""

    def check(self, text: str, expected: list[str]) -> None:
        self.assertEqual(yfcc.classify(text), expected, text)

    def test_positive(self):
        self.check("new wifi router set up", ["router"])
        self.check("Linksys WRT54G router \n linksys,router,wireless", ["router"])
        self.check("APC Back-UPS 500 under my desk", ["ups"])
        self.check("ups battery backup for the server \n apc,ups", ["ups"])
        self.check("LED flashlight \n maglite,led", ["rechargeable_lamp"])
        self.check("coleman camping lantern", ["rechargeable_lamp"])
        self.check("car battery died", ["battery_12v"])
        self.check("Anker power bank 10000mAh", ["powerbank"])
        self.check("Goal Zero Yeti 400 solar generator", ["power_station"])
        self.check("power bank with 4 blue LED lights", ["powerbank", "led_indicator"])
        self.check("battery percentage 85% charged", ["display_percent"])

    def test_negative(self):
        self.check("UPS truck on the highway", [])
        self.check("woodworking router table \n router,wood,jig", [])
        self.check("Chinese paper lantern festival", [])
        self.check("Battery Park, New York", [])
        self.check("World Bank power plant", [])
        self.check("ups and downs of life", [])
        self.check("backups of my photos", [])


class CaptionRules(unittest.TestCase):
    """Generated descriptions (CommonCatalog recap, Megalith Florence-2)."""

    def check(self, text: str, expected: list[str]) -> None:
        self.assertEqual(cc_recap.classify(text), expected, text)

    def test_positive(self):
        self.check("The image shows a black Wi-Fi router with two antennas on a wooden desk.", ["router"])
        self.check("A white portable charger lies next to a smartphone.", ["powerbank"])
        self.check("A portable power station with several outlets and a digital display showing 85 percent battery.",
                   ["power_station", "display_percent"])
        self.check("A red flashlight on a table.", ["rechargeable_lamp"])
        self.check("A close-up of a car battery in an engine bay.", ["battery_12v"])
        self.check("A power bank with four small blue LED lights glowing on its side.", ["powerbank", "led_indicator"])
        self.check("An uninterruptible power supply unit under a desk.", ["ups"])

    def test_negative(self):
        self.check("A woodworking router bit on a workbench.", [])
        self.check("Paper lanterns hang over a street during a festival.", [])
        self.check("A sunny beach with palm trees.", [])
        self.check("A UPS delivery truck parked on the street.", [])

    def test_people(self):
        self.assertTrue(cc_recap.PEOPLE.search("A man holds a flashlight."))
        self.assertFalse(cc_recap.PEOPLE.search("A hand holds a flashlight."))


class Helpers(unittest.TestCase):
    def test_license_code(self):
        self.assertEqual(license_code("by", "2.0"), "CC-BY-2.0")
        self.assertEqual(license_code("by-sa", "4.0"), "CC-BY-SA-4.0")
        self.assertEqual(license_code("cc0", "1.0"), "CC0-1.0")
        self.assertIsNone(license_code("by-nc", "2.0"))
        self.assertIsNone(license_code("by-nd", "4.0"))

    def test_split_is_deterministic_and_grouped(self):
        self.assertEqual(split_for_group("yfcc-123@N01"), split_for_group("yfcc-123@N01"))
        splits = [split_for_group(f"g{i}") for i in range(2000)]
        share = {s: splits.count(s) / len(splits) for s in ("train", "val", "test")}
        self.assertAlmostEqual(share["train"], 0.70, delta=0.04)
        self.assertAlmostEqual(share["val"], 0.15, delta=0.04)
        self.assertAlmostEqual(share["test"], 0.15, delta=0.04)

    def test_robot_tokens_include_extra_crawlers(self):
        for t in ("ClaudeBot", "Claude-User", "anthropic-ai"):
            self.assertIn(t, ROBOT_TOKENS)

    def test_crop_box_margin_and_size_check(self):
        from PIL import Image

        im = Image.new("RGB", (400, 300), (200, 200, 200))
        buf = io.BytesIO()
        im.save(buf, "JPEG")
        out, frame = crop_box(buf.getvalue(), (100, 100, 100, 50), (400, 300))
        self.assertEqual(frame, "rotated")
        crop = Image.open(io.BytesIO(out))
        self.assertEqual(crop.size, (130, 65))  # 15 % margin on each side
        none, reason = crop_box(buf.getvalue(), (0, 0, 10, 10), (999, 999))
        self.assertIsNone(none)
        self.assertIn("size mismatch", reason)


if __name__ == "__main__":
    unittest.main()
