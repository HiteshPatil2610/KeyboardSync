"""Temporary, uniform lighting for the Legion 24-zone C195 on Windows."""

from __future__ import annotations

import os
import struct
import sys
import time
from collections import deque
from contextlib import ExitStack
from typing import Any

from keyboardsync.backend import LegionC195HIDBackend as C195
from keyboardsync.models import RGB, ZoneFrame
from keyboardsync.windows_event import Instance


def _write(device: Any, report: bytes) -> None:
    if device.send_feature_report(report) != len(report):
        raise OSError(f"Incomplete keyboard report {report[0]}")


def _interface(devices: list[dict[str, object]], number: int, role: str) -> bytes:
    matches = [
        d for d in devices
        if d["vendor_id"] == C195.VENDOR_ID and d["product_id"] == C195.PRODUCT_ID
        and d["interface_number"] == number and d[role]
    ]
    if len(matches) != 1:
        raise RuntimeError(f"Expected one C195 interface {number} · check --list-hid")
    path = matches[0]["path"]
    if not isinstance(path, bytes) or not path:
        raise RuntimeError(f"Missing C195 interface {number} path")
    release = matches[0]["release_number"]
    if not isinstance(release, int) or release < 19:
        raise RuntimeError("C195 lighting requires device release 19 or later")
    return path


class LegionC195LampArray:
    """Use Lenovo's ownership switch once, then standard HID range updates."""

    def __init__(self) -> None:
        if sys.platform != "win32":
            raise RuntimeError("Legion C195 sync requires Windows")
        try:
            import hid
        except ImportError as error:
            raise RuntimeError('Install keyboard support with pip install -e ".[hid]"') from error

        devices = C195.enumerate_interfaces(hid)
        control_path = _interface(devices, 0, "is_lighting_interface")
        lamp_path = _interface(devices, 1, "is_lamp_array")
        self._recent: deque[tuple[float, RGB]] = deque()
        self._next_check = 0.0
        self._closed = False
        with ExitStack() as setup:
            # A hidden preview and a visible zone editor must never compete.
            if os.name == "nt":
                owner = Instance("LampArray")
                setup.callback(owner.close)
                if owner.exists:
                    raise RuntimeError("Keyboard busy. Stop sync or release it in the other tray app.")
            self._control = hid.device()
            setup.callback(self._control.close)
            self._control.open_path(control_path)
            self._lamps = hid.device()
            setup.callback(self._lamps.close)
            self._lamps.open_path(lamp_path)
            self._validate_lamps()
            self.initial_zones = self.read_zones()

            # Register each inverse before sending. A short write can still
            # reach the controller. ExitStack also runs both releases on error.
            setup.callback(self._set_autonomous, True)
            self._set_autonomous(False)
            setup.callback(_write, self._lamps, b"\x06\x01")
            _write(self._lamps, b"\x06\x00")
            time.sleep(0.05)
            self._resources = setup.pop_all()

    def _validate_lamps(self) -> None:
        info = bytes(self._lamps.get_feature_report(1, 51))
        if len(info) < 23 or info[:3] != b"\x01\x18\x00":
            raise RuntimeError("Expected a 24-zone LampArray")
        for index in range(C195.ZONE_COUNT):
            _write(self._lamps, struct.pack("<BH", 2, index))
            data = bytes(self._lamps.get_feature_report(3, 51))
            if (
                len(data) < 29 or data[:3] != struct.pack("<BH", 3, index)
                or data[23:28] != bytes((255, 255, 255, 1, 1))
            ):
                raise RuntimeError(f"Unexpected C195 lamp attributes for lamp {index}")

    def _set_autonomous(self, enabled: bool) -> None:
        command = bytes((7, 0xAA, 1, 0, int(enabled)))
        _write(self._control, command.ljust(C195.REPORT_SIZE, b"\0"))
        time.sleep(0.15)

    def read_zones(self) -> tuple[RGB, ...]:
        """Query the controller's one-based IDs, distinct from LampArray indices."""
        if self._closed:
            raise RuntimeError("Keyboard sync is closed")
        _write(self._control, b"\x07\x03\xbc\x03".ljust(C195.REPORT_SIZE, b"\0"))
        data = bytes(self._control.get_feature_report(7, C195.REPORT_SIZE))
        if len(data) < 124 or data[:4] != b"\x07\x03\x7c\x00":
            raise RuntimeError("Invalid keyboard color response")
        zones = list(struct.iter_unpack("<HBBB", data[4:124]))
        if [z[0] for z in zones] != list(range(1, C195.ZONE_COUNT + 1)):
            raise RuntimeError("Invalid keyboard zone IDs")
        return tuple(RGB(r, g, b) for _, r, g, b in zones)

    def send(self, frame: ZoneFrame) -> None:
        if self._closed:
            raise RuntimeError("Keyboard sync is closed")
        color = frame.colors[0]
        if frame.colors != (color,) * C195.ZONE_COUNT:
            raise ValueError("C195 LampArray sync requires one color across 24 zones")
        # LampRangeUpdate, update complete, first/last index, RGB, intensity.
        report = struct.pack(
            "<BBHHBBBB", 5, 1, 0, 23, color.red, color.green, color.blue, 1
        )
        _write(self._lamps, report)
        now = time.monotonic()
        if not self._recent:
            self._next_check = now + 0.18
        self._recent.append((now, color))
        self._prune_history(now)

    def apply_zones(self, layout: tuple[RGB | None, ...]) -> tuple[RGB, ...]:
        """Apply one manual layout. Unassigned lamps keep their original colors."""
        colors = self.write_zones(layout)
        time.sleep(0.18)
        actual = self.read_zones()
        wrong = [str(i) for i, (a, b) in enumerate(zip(actual, colors, strict=True), 1)
                 if a != b]
        if wrong:
            raise RuntimeError("Color mismatch in zones " + ", ".join(wrong))
        return actual

    def write_zones(self, layout: tuple[RGB | None, ...]) -> tuple[RGB, ...]:
        """Send one frame. Animated callers check readback on a separate cadence."""
        if self._closed:
            raise RuntimeError("Keyboard control is closed")
        if len(layout) != C195.ZONE_COUNT:
            raise ValueError("Expected 24 zone colors")
        colors = tuple(
            color if color is not None else original
            for color, original in zip(layout, self.initial_zones, strict=True)
        )
        # Each range uses zero-based inclusive indices. Commit on the last one.
        first = 0
        for last, color in enumerate(colors):
            final = last == len(colors) - 1
            if not final and colors[last + 1] == color:
                continue
            _write(self._lamps, struct.pack(
                "<BBHHBBBB", 5, int(final), first, last,
                color.red, color.green, color.blue, 1,
            ))
            first = last + 1
        return colors

    def _prune_history(self, now: float) -> None:
        # Include the color in effect at the start of the 250 ms lag window.
        while len(self._recent) > 1 and self._recent[1][0] <= now - 0.25:
            self._recent.popleft()

    def check_output(self) -> RGB | None:
        """Check all zones at startup and once a second, even on a static screen."""
        now = time.monotonic()
        if not self._recent or now < self._next_check:
            return None
        self._prune_history(now)
        zones = self.read_zones()
        if len(set(zones)) != 1:
            raise RuntimeError("The 24 keyboard zones disagree")
        if all(zones[0] != color for _, color in self._recent):
            raise RuntimeError(f"Keyboard reports {zones[0].hex}, sent {self._recent[-1][1].hex}")
        self._next_check = now + 1.0
        return zones[0]

    def close(self) -> None:
        if not self._closed:
            self._closed = True
            self._resources.close()
