from __future__ import annotations

import unittest

from PIL import Image, ImageDraw

from keyboardsync.hue_analysis import DominantHueAnalyzer
from keyboardsync.models import RGB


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
        image = Image.new("RGB", (200, 100), (128, 128, 128))
        ImageDraw.Draw(image).rectangle((0, 0, 59, 99), fill="green")

        result = self.analyzer.analyze(image)

        self.assertIsNotNone(result.hue_degrees)
        self.assertTrue(95 <= result.hue_degrees <= 145)
        self.assertLess(result.chromatic_coverage, 0.4)

    def test_white_is_selected_for_a_bright_neutral_screen(self) -> None:
        image = Image.new("RGB", (180, 100), "white")

        result = self.analyzer.analyze(image)

        self.assertEqual(result.kind, "white")
        self.assertIsNone(result.hue_degrees)
        self.assertEqual(result.color.hex, "#FFFFFF")
        self.assertEqual(result.histogram_share, 1.0)
        self.assertEqual(result.white_coverage, 1.0)

    def test_dark_area_dims_white_between_10_and_85_percent(self) -> None:
        for dark, percent in [
            (0, 100), (5, 100), (10, 100), (11, 98.8), (25, 82),
            (50, 52), (75, 22), (84, 11.2), (85, 10), (90, 10), (100, 10),
        ]:
            with self.subTest(dark=dark):
                image = Image.new("RGB", (10, 10))
                image.putdata([(0, 0, 0)] * dark + [(255, 255, 255)] * (100 - dark))
                result = self.analyzer.analyze(image)
                self.assertEqual(result.dark_coverage, dark / 100)
                self.assertAlmostEqual(result.brightness, percent / 100)
                if dark < 100:
                    self.assertEqual(result.color.hex, "#FFFFFF")
                level = round(255 * result.brightness)
                self.assertEqual(result.keyboard_color(), RGB(level, level, level))

    def test_charcoal_dims_color_and_black_keeps_last_hue(self) -> None:
        image = Image.new("RGB", (20, 10), (32, 32, 32))
        image.paste((0, 100, 255), (0, 0, 1, 10))
        result = self.analyzer.analyze(image)
        self.assertEqual(result.keyboard_color(), RGB(0, 10, 26))
        black = self.analyzer.analyze(Image.new("RGB", (10, 10)))
        self.assertEqual(black.keyboard_color(result.keyboard_color()), RGB(0, 10, 26))

    def test_dark_coverage_excludes_overlay_and_weights_gray(self) -> None:
        image = Image.new("RGB", (20, 10), (60, 60, 60))
        image.paste("black", (0, 0, 10, 10))
        result = self.analyzer.analyze(image, (0, 0, 10, 10))
        self.assertEqual(result.dark_coverage, 0.5)

    def test_white_wins_when_its_bright_area_is_larger(self) -> None:
        image = Image.new("RGB", (100, 100), "white")
        ImageDraw.Draw(image).rectangle((0, 0, 39, 99), fill="blue")

        result = self.analyzer.analyze(image)

        self.assertEqual(result.kind, "white")
        self.assertGreater(result.color.red, 240)
        self.assertGreater(result.white_coverage, 0.5)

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
        self.assertEqual(result.white_coverage, 0.0)
        self.assertEqual(result.kind, "average")


if __name__ == "__main__":
    unittest.main()
