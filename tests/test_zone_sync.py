import unittest
from unittest.mock import Mock, patch

from PIL import Image

from keyboardsync.models import RGB
from keyboardsync.zone_picker import ZonePicker
from keyboardsync.zone_sync import CELL, SIZE, ZoneSync, bottom_band


class ZoneSyncTests(unittest.TestCase):
    def test_capture_band_at_monitor_offset(self):
        monitor = dict(left=-2560, top=80, width=2560, height=1600)
        self.assertEqual(bottom_band(monitor), dict(left=-2560, top=1480, width=2560, height=200))
        self.assertEqual(monitor["height"], 1600)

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

    @patch("keyboardsync.zone_picker.ZoneSync")
    def test_stop_while_hidden_closes_capture_and_device(self, source):
        p = ZonePicker.__new__(ZonePicker)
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
