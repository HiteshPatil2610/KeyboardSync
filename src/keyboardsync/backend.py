"""Output boundary for the preview and experimental Legion HID backends."""

from __future__ import annotations

import sys
from typing import Protocol

from keyboardsync.models import ZoneFrame


class OutputBackend(Protocol):
    def send(self, frame: ZoneFrame) -> None:
        """Consume a computed frame without knowing how it was produced."""


class ConsoleDryRunBackend:
    """Print zone colors for inspection; this backend never touches HID."""

    def __enter__(self) -> ConsoleDryRunBackend:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def send(self, frame: ZoneFrame) -> None:
        colors = " ".join(color.hex for color in frame.colors)
        timestamp = frame.captured_at.astimezone().strftime("%H:%M:%S.%f")[:-3]
        print(f"{timestamp}  {colors}", flush=True)

    def close(self) -> None:
        """Match the lifecycle API of hardware backends."""


class LegionC195HIDBackend:
    """Experimental direct-mode writer for the Legion C195 24-zone keyboard.

    The report layout is based on public OpenRGB protocol code. This backend
    deliberately avoids profile-save, profile-switch, and brightness commands.
    """

    VENDOR_ID = 0x048D
    PRODUCT_ID = 0xC195
    USAGE_PAGE = 0xFF89
    USAGE = 0x07
    LAMP_PAGE = 0x59
    LAMP_USAGE = 0x01
    REPORT_ID = 0x07
    REPORT_SIZE = 960
    GET_ACTIVE_PROFILE = 0xCA
    DIRECT_UPDATE = 0xA1
    SET_DIRECT_MODE = 0xD0
    ZONE_COUNT = 24

    def __init__(self, *, reassert_direct_mode_each_frame: bool = False) -> None:
        if sys.platform != "win32":
            raise RuntimeError("The Legion C195 backend currently supports Windows only")
        try:
            import hid
        except ImportError as error:
            raise RuntimeError(
                'HID support is optional; install it with: '
                'python -m pip install -e ".[hid]"'
            ) from error

        devices = self.enumerate_interfaces(hid)
        matching = [
            item
            for item in devices
            if item.get("usage_page") == self.USAGE_PAGE
            and item.get("usage") == self.USAGE
        ]
        if not matching:
            raise RuntimeError(
                "No Legion C195 lighting HID interface found "
                "(expected VID_048D&PID_C195, usage page 0xFF89, usage 0x07). "
                "Run --list-hid to inspect matching USB interfaces."
            )
        if len(matching) != 1:
            raise RuntimeError(
                f"Found {len(matching)} matching Legion C195 lighting interfaces; "
                "refusing to guess which one to open."
            )

        path = matching[0].get("path")
        if path is None:
            raise RuntimeError("The C195 lighting interface did not provide a HID path")

        self._device = hid.device()
        self._closed = False
        self._direct_mode_may_be_active = False
        self._active_profile: int | None = None
        self._reassert_direct_mode_each_frame = reassert_direct_mode_each_frame
        try:
            self._device.open_path(path)
            self._active_profile = self._read_active_profile()
            # Mark before sending: a failed write may still have reached firmware.
            self._direct_mode_may_be_active = True
            self._set_direct_mode(enabled=True)
        except BaseException:
            try:
                self._best_effort_disable()
            finally:
                self._close_device()
            raise

    @classmethod
    def enumerate_interfaces(cls, hid_module: object | None = None) -> list[dict[str, object]]:
        """Return C195 HID interfaces with identifiers safe for local diagnostics."""
        if hid_module is None:
            try:
                import hid as hid_module
            except ImportError as error:
                raise RuntimeError(
                    'HID support is optional; install it with: '
                    'python -m pip install -e ".[hid]"'
                ) from error

        enumerate_devices = getattr(hid_module, "enumerate", None)
        if enumerate_devices is None:
            raise RuntimeError("The installed hidapi package does not expose enumerate()")
        return [
            {
                "vendor_id": int(device.get("vendor_id", 0)),
                "product_id": int(device.get("product_id", 0)),
                "usage_page": int(device.get("usage_page", 0)),
                "usage": int(device.get("usage", 0)),
                "interface_number": int(device.get("interface_number", -1)),
                "release_number": int(device.get("release_number", 0)),
                "product_string": device.get("product_string"),
                "is_lighting_interface": (
                    int(device.get("usage_page", 0)) == cls.USAGE_PAGE
                    and int(device.get("usage", 0)) == cls.USAGE
                ),
                "is_lamp_array": (
                    int(device.get("usage_page", 0)) == cls.LAMP_PAGE
                    and int(device.get("usage", 0)) == cls.LAMP_USAGE
                ),
                "path": device.get("path"),
            }
            for device in enumerate_devices(cls.VENDOR_ID, cls.PRODUCT_ID)
        ]

    def __enter__(self) -> LegionC195HIDBackend:
        return self

    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None:
        if exc_type is None:
            self.close()
        else:
            try:
                self._best_effort_disable()
            finally:
                self._close_device()

    def send(self, frame: ZoneFrame) -> None:
        if self._closed:
            raise RuntimeError("The Legion C195 HID backend is closed")
        if len(frame.colors) != self.ZONE_COUNT:
            raise ValueError(
                f"The C195 keyboard requires {self.ZONE_COUNT} colors per frame"
            )

        # The D0/A1 streaming path is not validated for C195. Keep the default
        # experiment to one D0 at startup; reassert only when explicitly asked
        # for a protocol comparison.
        if self._reassert_direct_mode_each_frame:
            self._set_direct_mode(enabled=True)
        packet = bytearray(self.REPORT_SIZE)
        packet[0] = self.REPORT_ID
        packet[1] = self.DIRECT_UPDATE
        packet[2] = (self.ZONE_COUNT * 5) & 0xFF
        packet[3] = (self.ZONE_COUNT * 5) >> 8
        offset = 4
        for zone_id, color in enumerate(frame.colors, start=1):
            packet[offset] = zone_id & 0xFF
            packet[offset + 1] = (zone_id >> 8) & 0xFF
            packet[offset + 2] = color.red
            packet[offset + 3] = color.green
            packet[offset + 4] = color.blue
            offset += 5
        self._send_feature_report(packet)

    def close(self) -> None:
        if self._closed:
            return
        try:
            self._best_effort_disable(raise_errors=True)
        finally:
            self._close_device()

    def _read_active_profile(self) -> int:
        packet = bytearray(self.REPORT_SIZE)
        packet[0] = self.REPORT_ID
        packet[1] = self.GET_ACTIVE_PROFILE
        packet[2] = 1  # Gen10 payload length, little-endian in bytes 2-3.
        self._send_feature_report(packet)
        response = self._device.get_feature_report(self.REPORT_ID, self.REPORT_SIZE)
        if (
            len(response) <= 4
            or response[0] != self.REPORT_ID
        ):
            raise RuntimeError(
                "Could not read the keyboard's active lighting profile; "
                "no direct-mode command was sent."
            )
        return int(response[4])

    def _set_direct_mode(self, *, enabled: bool) -> None:
        if self._active_profile is None:
            raise RuntimeError("The keyboard's active profile is unknown")
        packet = bytearray(self.REPORT_SIZE)
        packet[0] = self.REPORT_ID
        packet[1] = self.SET_DIRECT_MODE
        packet[2] = 2  # Gen10 payload length, little-endian in bytes 2-3.
        packet[4] = 0x01 if enabled else 0x02
        packet[5] = self._active_profile
        self._send_feature_report(packet)
        self._direct_mode_may_be_active = enabled

    def _send_feature_report(self, packet: bytearray) -> None:
        result = self._device.send_feature_report(packet)
        if result is not None and int(result) < 0:
            raise OSError("HIDAPI reported a failed feature-report write")

    def _best_effort_disable(self, *, raise_errors: bool = False) -> None:
        if not self._direct_mode_may_be_active or self._active_profile is None:
            return
        try:
            self._set_direct_mode(enabled=False)
        except Exception:
            if raise_errors:
                raise

    def _close_device(self) -> None:
        if not self._closed:
            try:
                self._device.close()
            finally:
                self._closed = True


class LegionC195ProfileBackend:
    """Write one uniform static color through the captured C195 profile report.

    The 0xCB report was observed in Legion Space USB captures. It updates a
    saved keyboard profile, so constructing this backend requires an explicit
    profile ID from the caller. This is not a verified high-rate streaming API.
    """

    VENDOR_ID = LegionC195HIDBackend.VENDOR_ID
    PRODUCT_ID = LegionC195HIDBackend.PRODUCT_ID
    USAGE_PAGE = LegionC195HIDBackend.USAGE_PAGE
    USAGE = LegionC195HIDBackend.USAGE
    REPORT_ID = 0x07
    REPORT_SIZE = 960
    SAVE_PROFILE_GROUP = 0xCB
    PAYLOAD_SIZE = 0x46
    ZONE_COUNT = 24
    # Captured from the user's Legion Space static-color transaction. The
    # report profile ID, RGB triplet and 24 zone IDs are filled per update.
    PROFILE_GROUP_HEADER = bytes.fromhex(
        "01 01 01 06 01 0B 02 00 03 00 04 04 05 02 06 00 01"
    )

    def __init__(self, *, profile_id: int) -> None:
        if not 0 <= profile_id <= 0xFF:
            raise ValueError("profile_id must be between 0 and 255")
        if sys.platform != "win32":
            raise RuntimeError("The Legion C195 backend currently supports Windows only")
        try:
            import hid
        except ImportError as error:
            raise RuntimeError(
                'HID support is optional; install it with: '
                'python -m pip install -e "[hid]"'
            ) from error

        devices = LegionC195HIDBackend.enumerate_interfaces(hid)
        matching = [
            item
            for item in devices
            if item.get("usage_page") == self.USAGE_PAGE
            and item.get("usage") == self.USAGE
        ]
        if not matching:
            raise RuntimeError(
                "No Legion C195 lighting HID interface found "
                "(expected VID_048D&PID_C195, usage page 0xFF89, usage 0x07). "
                "Run --list-hid to inspect matching USB interfaces."
            )
        if len(matching) != 1:
            raise RuntimeError(
                f"Found {len(matching)} matching Legion C195 lighting interfaces; "
                "refusing to guess which one to open."
            )

        path = matching[0].get("path")
        if path is None:
            raise RuntimeError("The C195 lighting interface did not provide a HID path")

        self.profile_id = profile_id
        self._device = hid.device()
        self._closed = False
        try:
            self._device.open_path(path)
        except BaseException:
            self._close_device()
            raise

    def __enter__(self) -> LegionC195ProfileBackend:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def send(self, frame: ZoneFrame) -> None:
        if self._closed:
            raise RuntimeError("The Legion C195 profile backend is closed")
        if len(frame.colors) != self.ZONE_COUNT:
            raise ValueError(
                f"The C195 keyboard requires {self.ZONE_COUNT} colors per frame"
            )
        color = frame.colors[0]
        if any(item != color for item in frame.colors[1:]):
            raise ValueError(
                "The C195 profile backend only supports one shared color across all zones"
            )

        packet = bytearray(self.REPORT_SIZE)
        packet[0] = self.REPORT_ID
        packet[1] = self.SAVE_PROFILE_GROUP
        packet[2] = self.PAYLOAD_SIZE
        packet[3] = 0
        packet[4] = self.profile_id
        packet[5:22] = self.PROFILE_GROUP_HEADER
        packet[22:25] = bytes((color.red, color.green, color.blue))
        packet[25] = self.ZONE_COUNT
        offset = 26
        for zone_id in range(1, self.ZONE_COUNT + 1):
            packet[offset] = zone_id
            packet[offset + 1] = 0
            offset += 2

        result = self._device.send_feature_report(packet)
        if result is not None and int(result) < 0:
            raise OSError("HIDAPI reported a failed C195 profile write")
        if sys.stdout is not None:
            print(
                f"Sent profile update: profile {self.profile_id}, color {color.hex}",
                flush=True,
            )

    def close(self) -> None:
        self._close_device()

    def _close_device(self) -> None:
        if not self._closed:
            try:
                self._device.close()
            finally:
                self._closed = True
