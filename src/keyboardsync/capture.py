"""Monitor capture backed by Python MSS."""

from __future__ import annotations

from typing import Any

from mss import MSS
from PIL import Image


class MonitorCapture:
    """Capture a selected MSS monitor (0 is the virtual desktop)."""

    def __init__(self, monitor_index: int = 1) -> None:
        self.monitor_index = monitor_index
        self._capture: MSS | None = None

    def __enter__(self) -> MonitorCapture:
        self._capture = MSS()
        monitor_count = len(self._capture.monitors)
        if not 0 <= self.monitor_index < monitor_count:
            self._capture.close()
            self._capture = None
            raise ValueError(
                f"Monitor {self.monitor_index} is unavailable; "
                f"choose an index from 0 to {monitor_count - 1}"
            )
        return self

    def __exit__(self, *_: Any) -> None:
        if self._capture is not None:
            self._capture.close()
            self._capture = None

    @staticmethod
    def list_monitors() -> list[dict[str, Any]]:
        with MSS() as capture:
            monitors: list[dict[str, Any]] = []
            for index, monitor in enumerate(capture.monitors):
                if isinstance(monitor, dict):
                    details = dict(monitor)
                else:
                    details = {
                        key: getattr(monitor, key)
                        for key in ("left", "top", "width", "height")
                        if hasattr(monitor, key)
                    }
                monitors.append({"index": index, **details})
            return monitors

    def grab(self) -> Image.Image:
        if self._capture is None:
            raise RuntimeError("Use MonitorCapture as a context manager")
        shot = self._capture.grab(self._capture.monitors[self.monitor_index])
        return Image.frombytes("RGB", (shot.width, shot.height), bytes(shot.rgb))
