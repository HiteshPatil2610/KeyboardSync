"""Protocol and preview tests. All HID operations use fake devices."""

import io
import struct
import sys
import unittest
from contextlib import redirect_stderr
from datetime import datetime, timezone
from unittest.mock import Mock, patch

from keyboardsync.lamp_array import LegionC195LampArray
from keyboardsync.models import RGB, ZoneFrame
from keyboardsync.preview import ScreenColorPreview


RED = RGB(255, 0, 0)
GREEN = RGB(0, 255, 0)
BLUE = RGB(0, 0, 255)
ACQUIRE = bytes.fromhex("07 AA 01 00 00").ljust(960, b"\0")
RELEASE = bytes.fromhex("07 AA 01 00 01").ljust(960, b"\0")
QUERY = bytes.fromhex("07 03 BC 03").ljust(960, b"\0")


def frame(color):
    return ZoneFrame((color,) * 24, datetime.now(timezone.utc))


def response(color):
    return b"\x07\x03\x7c\x00" + b"".join(
        struct.pack("<HBBB", i, color.red, color.green, color.blue)
        for i in range(1, 25)
    )


class LampArrayTests(unittest.TestCase):
    def setUp(self):
        platform = self.enterContext(patch("keyboardsync.lamp_array.os"))
        platform.name = "nt"
        self.owner = self.enterContext(patch("keyboardsync.lamp_array.Instance")).return_value
        self.owner.exists = False
        self.control = Mock()
        self.lamps = Mock()
        self.reports = []
        self.short = None
        self.control.send_feature_report.side_effect = self.record
        self.lamps.send_feature_report.side_effect = self.record
        self.control.get_feature_report.return_value = response(RED)
        self.lamps.get_feature_report.side_effect = [
            b"\x01\x18\x00" + bytes(20),
            *(struct.pack("<BH", 3, i) + bytes(20) + b"\xff\xff\xff\x01\x01\x00"
              for i in range(24)),
        ]
        self.hid = Mock()
        self.hid.device.side_effect = [self.control, self.lamps]
        ids = dict(vendor_id=0x048D, product_id=0xC195, release_number=19)
        self.devices = [
            dict(ids, interface_number=0, usage_page=1, usage=6, path=b"keyboard"),
            dict(ids, interface_number=1, usage_page=89, usage=1, path=b"lamps"),
            dict(ids, interface_number=0, usage_page=65417, usage=7, path=b"vendor"),
        ]
        self.hid.enumerate.return_value = self.devices
        self.enterContext(patch.dict(sys.modules, {"hid": self.hid}))
        self.enterContext(patch("keyboardsync.lamp_array.sys", platform="win32"))
        self.clock = self.enterContext(patch("keyboardsync.lamp_array.time"))
        self.clock.monotonic.return_value = 0

    def record(self, data):
        self.reports.append(data)
        return len(data) - int(data == self.short)

    def connect(self):
        device = LegionC195LampArray()
        self.addCleanup(device.close)
        return device

    def test_background_owner_blocks_second_writer(self):
        self.owner.exists = True
        with self.assertRaisesRegex(RuntimeError, "Keyboard busy"):
            self.connect()
        self.hid.device.assert_not_called()
        self.owner.close.assert_called_once()

    def test_single_handoff_two_colors_and_ordered_release(self):
        device = self.connect()
        self.hid.enumerate.assert_called_once_with(0x048D, 0xC195)
        self.control.open_path.assert_called_once_with(b"vendor")
        self.lamps.open_path.assert_called_once_with(b"lamps")
        device.send(frame(GREEN))
        device.send(frame(BLUE))
        device.close()
        device.close()
        self.assertEqual(self.reports, [
            *(struct.pack("<BH", 2, i) for i in range(24)),
            QUERY, ACQUIRE, b"\x06\x00",
            bytes.fromhex("05 01 00 00 17 00 00 FF 00 01"),
            bytes.fromhex("05 01 00 00 17 00 00 00 FF 01"),
            b"\x06\x01", RELEASE,
        ])
        self.control.close.assert_called_once()
        self.lamps.close.assert_called_once()
        with self.assertRaises(RuntimeError):
            device.send(frame(GREEN))

    def test_ambiguous_interface_refused_before_open(self):
        self.devices.append(self.devices[1])
        with self.assertRaises(RuntimeError):
            self.connect()
        self.hid.device.assert_not_called()

    def test_incompatible_lamp_array_refused_before_control(self):
        self.lamps.get_feature_report.side_effect = [b"\x01\x04\x00" + bytes(20)]
        with self.assertRaises(RuntimeError):
            self.connect()
        self.assertEqual(self.reports, [])
        self.control.close.assert_called_once()
        self.lamps.close.assert_called_once()

    def test_invalid_readback_prevents_handoff(self):
        self.control.get_feature_report.return_value = response(RED)[:-5] + bytes(5)
        with self.assertRaisesRegex(RuntimeError, "zone IDs"):
            self.connect()
        self.assertNotIn(ACQUIRE, self.reports)

    def test_short_host_write_rolls_back_both_modes(self):
        self.short = b"\x06\x00"
        with self.assertRaises(OSError):
            self.connect()
        self.assertEqual(self.reports[-2:], [b"\x06\x01", RELEASE])
        self.control.close.assert_called_once()
        self.lamps.close.assert_called_once()

    def test_lamp_release_error_still_returns_firmware_control(self):
        device = self.connect()
        self.short = b"\x06\x01"
        with self.assertRaises(OSError):
            device.close()
        self.assertEqual(self.reports[-1], RELEASE)
        self.control.close.assert_called_once()
        self.lamps.close.assert_called_once()

    def test_only_uniform_colors_are_allowed(self):
        device = self.connect()
        for colors in ((RED,), (RED,) * 23 + (BLUE,)):
            with self.assertRaises(ValueError):
                device.send(ZoneFrame(colors, datetime.now(timezone.utc)))
        self.assertEqual(self.reports[-1], b"\x06\x00")

    def test_manual_ranges_keep_untouched_zones_and_commit_once(self):
        device = self.connect()
        layout = (None,) + (GREEN,) * 22 + (BLUE,)
        expected = (RED,) + layout[1:]
        self.control.get_feature_report.return_value = (
            response(RED)[:9] + response(GREEN)[9:-5] + response(BLUE)[-5:]
        )
        self.assertEqual(device.apply_zones(layout), expected)
        self.assertEqual(self.reports[-4:], [
            bytes.fromhex("05 00 00 00 00 00 FF 00 00 01"),
            bytes.fromhex("05 00 01 00 16 00 00 FF 00 01"),
            bytes.fromhex("05 01 17 00 17 00 00 00 FF 01"),
            QUERY,
        ])

    def test_manual_individual_zones_and_off(self):
        device = self.connect()
        colors = tuple(RGB(i, 2*i, 3*i) for i in range(24))
        self.control.get_feature_report.return_value = response(RED)[:4] + b"".join(
            struct.pack("<HBBB", i+1, i, i*2, i*3) for i in range(24)
        )
        self.assertEqual(device.apply_zones(colors), colors)
        writes = [r for r in self.reports if r[0] == 5]
        self.assertEqual(len(writes), 24)
        for i, report in enumerate(writes):
            self.assertEqual(report, bytes((5, int(i == 23), i, 0, i, 0, i, i*2, i*3, 1)))

    def test_manual_wrong_zone_and_invalid_layout(self):
        device = self.connect()
        with self.assertRaises(ValueError):
            device.apply_zones((None,) * 23)
        with self.assertRaisesRegex(RuntimeError, "zones 24"):
            device.apply_zones((None,) * 23 + (BLUE,))
        device.close()
        with self.assertRaises(RuntimeError):
            device.apply_zones((RED,) * 24)

    def test_readback_accepts_brief_lag_but_rejects_stale_color(self):
        device = self.connect()
        device.send(frame(RED))
        self.clock.monotonic.return_value = 0.15
        device.send(frame(BLUE))
        self.assertIsNone(device.check_output())
        self.clock.monotonic.return_value = 0.2
        self.assertEqual(device.check_output(), RED)
        self.clock.monotonic.return_value = 1.3
        with self.assertRaisesRegex(RuntimeError, "#FF0000.*#0000FF"):
            device.check_output()

    def test_one_incorrect_zone_fails_the_check(self):
        device = self.connect()
        device.send(frame(GREEN))
        self.control.get_feature_report.return_value = response(GREEN)[:-3] + bytes(3)
        self.clock.monotonic.return_value = 0.2
        with self.assertRaisesRegex(RuntimeError, "disagree"):
            device.check_output()

    def test_preview_checks_an_unchanged_screen_and_stops_on_override(self):
        preview = ScreenColorPreview.__new__(ScreenColorPreview)
        preview.root = Mock()
        preview.sync_button = Mock()
        preview.mode_badge = Mock()
        preview.sync_status = Mock()
        preview.sync_status_label = Mock()
        preview.keyboard_backend = preview.last_reported_color = None
        preview.paused = False
        preview.latest_color = GREEN
        preview._sync_color(GREEN)
        self.hid.device.assert_not_called()
        preview.toggle_keyboard_sync()
        self.control.get_feature_report.return_value = response(GREEN)
        self.clock.monotonic.return_value = 0.2
        preview._sync_color(GREEN)
        self.assertIn("24/24 reported #00FF00", preview.sync_status.set.call_args.args[0])
        self.control.get_feature_report.return_value = response(RED)
        self.clock.monotonic.return_value = 1.3
        with redirect_stderr(io.StringIO()):
            preview._sync_color(GREEN)
        self.assertIn("Sync stopped", preview.sync_status.set.call_args.args[0])
        self.assertIsNone(preview.keyboard_backend)
        self.assertEqual(sum(r[0] == 5 for r in self.reports), 1)
        self.assertEqual(self.reports[-2:], [b"\x06\x01", RELEASE])
