import unittest
from unittest.mock import Mock, patch

from PIL import Image

from keyboardsync.models import RGB
from keyboardsync.framing import PictureBounds
from keyboardsync.zone_picker import ZonePicker
from keyboardsync.zone_sync import CELL, SIZE, ZoneSync, bottom_band


class ZoneSyncTests(unittest.TestCase):
    def test_player_controls_and_seek_line_are_excluded(self):
        image = Image.new("RGB", (288, 180), (60, 65, 65))
        image.paste("blue", (0, 9, 288, 171))
        image.paste("white", (20, 4, 120, 6))
        image.paste("red", (0, 169, 288, 170))
        image.paste("white", (15, 174, 70, 178))
        sync = ZoneSync()
        colors = sync.analyze_screen(image, dict(width=2560, height=1600))
        self.assertEqual(sync.framing, "16:9")
        self.assertEqual(colors, (RGB(0, 0, 255),) * 24)

    def test_wide_narrow_and_full_content(self):
        for box in ((0, 30, 288, 150), (24, 0, 264, 180), (0, 0, 288, 180),
                    (0, 9, 288, 172), (93, 0, 195, 180)):
            with self.subTest(box=box):
                image = Image.new("RGB", (288, 180))
                image.paste("red", box)
                expected = (box[0], box[1], box[2], 180-box[1])
                self.assertEqual(PictureBounds().update(image), expected)

    def test_one_dark_edge_and_solid_black_are_not_bars(self):
        image = Image.new("RGB", (288, 180))
        self.assertEqual(PictureBounds().update(image), (0, 0, 288, 180))
        image.paste("blue", (0, 0, 288, 155))
        self.assertEqual(PictureBounds().update(image), (0, 0, 288, 180))

    def test_stable_resize_required(self):
        tracker = PictureBounds()
        image = Image.new("RGB", (288, 180))
        image.paste("white", (0, 9, 288, 171))
        self.assertEqual(tracker.update(image)[1], 9)
        image.paste("white", (0, 0, 288, 180))
        for _ in range(11):
            self.assertEqual(tracker.update(image)[1], 9)
        self.assertEqual(tracker.update(image)[1], 0)

    def test_top_and_bottom_halves_collapse_to_one_uniform_color(self):
        image = Image.new("RGB", SIZE, "red")
        image.paste("blue", (0, CELL//2, SIZE[0], CELL))
        self.assertEqual(ZoneSync().analyze(image), (RGB(255, 0, 255),) * 24)
        self.assertEqual(ZoneSync().analyze(image.transpose(Image.Transpose.FLIP_TOP_BOTTOM)),
                         (RGB(255, 0, 255),) * 24)

    def test_pillarbox_retains_24_distinct_zones(self):
        image = Image.new("RGB", (288, 180))
        for i in range(24):
            image.paste((255, i*8, 0), (24+i*10, 0, 34+i*10, 180))
        colors = ZoneSync().analyze_screen(image, dict(width=2560, height=1600))
        self.assertEqual(colors, tuple(RGB(255, i*8, 0) for i in range(24)))

    def test_capture_band_at_monitor_offset(self):
        monitor = dict(left=-2560, top=80, width=2560, height=1600)
        self.assertEqual(bottom_band(monitor), dict(left=-2560, top=1600, width=2560, height=80))
        self.assertEqual(monitor["height"], 1600)

    def test_only_bottom_five_percent_drives_paired_strips(self):
        for top, bottom, start, end in ((0, 180, 171, 180), (9, 171, 160, 168)):
            image = Image.new("RGB", (288, 180))
            image.paste("red", (0, top, 288, bottom))
            image.paste("blue", (0, start, 288, end))
            colors = ZoneSync(12).analyze_screen(image, dict(width=2560, height=1600))
            self.assertEqual(colors, (RGB(0, 0, 255),) * 24)

    def test_all_24_strips_at_full_output(self):
        image = Image.new("RGB", SIZE)
        for i in range(24):
            image.paste((51, i, 0), (i * CELL, 0, (i + 1) * CELL, CELL))
        colors = ZoneSync().analyze(image)
        self.assertEqual(colors, tuple(RGB(255, i * 5, 0) for i in range(24)))

    def test_dark_majority_and_smoothing_never_dim(self):
        sync = ZoneSync()
        image = Image.new("RGB", SIZE)
        self.assertEqual(sync.analyze(image), (RGB(255, 255, 255),) * 24)
        for color in ("red", "blue", "white", "purple"):
            image.paste(color, (0, 0, SIZE[0], 1))
            colors = sync.analyze(image)
            self.assertTrue(all(max(c.red, c.green, c.blue) == 255 for c in colors))
        self.assertEqual(sync.analyze(Image.new("RGB", SIZE)), colors)

    def test_dark_pixels_do_not_reduce_vivid_patch(self):
        image = Image.new("RGB", SIZE)
        image.paste((0, 0, 75), (0, 0, SIZE[0], 1))
        self.assertEqual(ZoneSync().analyze(image), (RGB(0, 0, 255),) * 24)

    def test_first_zone_isolation(self):
        picker = ZonePicker.__new__(ZonePicker)
        picker.screen = picker.timer = picker.effect = None
        picker.device = Mock()
        picker.refresh = Mock()
        picker.layout = [None] * 24
        picker.history = []
        picker.selected = {2}
        picker.test_first_zone()
        picker.device.apply_zones.assert_called_once_with(
            (RGB(255, 0, 0),) + (RGB(0, 0, 0),) * 23
        )
        self.assertIsNone(picker.timer)
        self.assertFalse(picker.selected)

    def test_grouped_lamps_hold_identical_color_during_transitions(self):
        for count in (12, 8, 6):
            sync = ZoneSync(count)
            size = 24 // count
            image = Image.new("RGB", SIZE)
            for i in range(24):
                image.paste((255, i*9, 0), (i*CELL, 0, (i+1)*CELL, CELL))
            for sample in (image, image.transpose(Image.Transpose.FLIP_LEFT_RIGHT),
                           Image.new("RGB", SIZE)):
                colors = sync.analyze(sample)
                self.assertEqual(len(colors), 24)
                for i in range(0, 24, size):
                    self.assertEqual(len(set(colors[i:i+size])), 1)
            sync.set_strips(24)
            self.assertEqual(len(set(sync.analyze(image))), 24)

    @patch("keyboardsync.zone_picker.ZoneSync")
    def test_stop_while_hidden_closes_capture_and_device(self, source):
        p = ZonePicker.__new__(ZonePicker)
        p.strips = 12
        p.root = Mock()
        p.root.winfo_viewable.return_value = False
        p.refresh = Mock()
        p.timer = p.effect = p.screen = None
        p.layout = [None] * 24
        p.history, p.selected, p.recent = [], set(), []
        p.device = device = Mock()
        colors = (RGB(255, 0, 0),) * 24
        source.return_value.sample.return_value = colors
        p.toggle_screen()
        device.apply_zones.assert_called_once_with(colors)
        p.tick()
        device.write_zones.assert_not_called()
        source.return_value.sample.return_value = (RGB(0, 0, 255),) * 24
        p.tick()
        device.write_zones.assert_called_once()
        p.toggle_screen()
        device.close.assert_called_once()
        source.return_value.close.assert_called_once()
        self.assertIsNone(p.timer)
