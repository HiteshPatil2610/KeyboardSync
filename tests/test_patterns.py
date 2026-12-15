import unittest
from unittest.mock import Mock

from keyboardsync.patterns import ANIMATED, STATIC, pattern
from keyboardsync.zone_picker import ZonePicker


class PatternTests(unittest.TestCase):
    def test_motion_and_static_frames(self):
        for name in (*ANIMATED, *STATIC):
            with self.subTest(name=name):
                first = pattern(name, 0)
                self.assertEqual(len(first), 24)
                self.assertGreater(len(set(first)), 1)
                self.assertEqual(first == pattern(name, 1.25), name in STATIC)

    def test_wave_moves_one_zone_in_quarter_second(self):
        start = pattern("Wave", 0)
        self.assertEqual(pattern("Wave", 0.25), start[-1:] + start[:-1])

    def test_random_transitions_are_continuous(self):
        self.assertEqual(pattern("Random", 1.99999), pattern("Random", 2))
        self.assertNotEqual(pattern("Shuffle", 0, 1), pattern("Shuffle", 0, 2))

    def test_switch_freeze_and_release(self):
        picker = ZonePicker.__new__(ZonePicker)
        picker.root = Mock()
        picker.refresh = Mock()
        picker.device = device = Mock()
        picker.effect = picker.timer = picker.screen = None
        picker.layout = [None] * 24
        picker.history = []
        picker.selected = set()
        picker.recent = []
        picker.play("Wave")
        picker.play("Random")
        picker.root.after_cancel.assert_called_once()
        picker.tick()
        device.write_zones.assert_called_once()
        picker.toggle(3)
        self.assertIsNone(picker.timer)
        picker.tick()
        device.write_zones.assert_called_once()
        picker.play("Rainbow")
        self.assertIsNone(picker.timer)
        picker.play("Ocean")
        picker.next_check = 0
        device.read_zones.return_value = ()
        picker.tick()
        device.close.assert_called_once()
        self.assertIsNone(picker.device)
        self.assertIsNone(picker.timer)
