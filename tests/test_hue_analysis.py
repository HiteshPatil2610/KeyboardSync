from __future__ import annotations

import unittest

from PIL import Image, ImageDraw

from keyboardsync.hue_analysis import DominantHueAnalyzer


class DominantHueAnalyzerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.analyzer = DominantHueAnalyzer()

    def test_largest_saturated_hue_cluster_wins(self) -> None:
        image = Image.new("RGB", (200, 100), "red")
        ImageDraw.Draw(image).rectangle((0, 0, 139, 99), fill="blue")

        result = self.analyzer.analyze(image)

        self.assertLessEqual(abs(result.hue_degrees - 240), 2)
        self.assertGreater(result.color.blue, result.color.red)
        self.assertGreater(result.histogram_share, 0.6)

    def test_neutral_background_does_not_outvote_a_clear_hue(self) -> None:
        image = Image.new("RGB", (200, 100), "white")
        ImageDraw.Draw(image).rectangle((0, 0, 59, 99), fill="green")

        result = self.analyzer.analyze(image)

        self.assertIsNotNone(result.hue_degrees)
        self.assertTrue(95 <= result.hue_degrees <= 145)
        self.assertLess(result.chromatic_coverage, 0.4)

    def test_overlay_rectangle_is_ignored(self) -> None:
        image = Image.new("RGB", (100, 100), "red")
        ImageDraw.Draw(image).rectangle((0, 0, 59, 99), fill="blue")

        result = self.analyzer.analyze(image, exclude_rect=(0, 0, 60, 100))

        self.assertEqual(result.hue_degrees, 0)
        self.assertGreater(result.color.red, result.color.blue)

    def test_neutral_screen_falls_back_to_average_rgb(self) -> None:
        image = Image.new("RGB", (180, 100), (128, 128, 128))

        result = self.analyzer.analyze(image)

        self.assertIsNone(result.hue_degrees)
        self.assertEqual(result.color.hex, "#808080")
        self.assertEqual(result.histogram_share, 0.0)
        self.assertEqual(result.chromatic_coverage, 0.0)


if __name__ == "__main__":
    unittest.main()
