"""Output boundary. This first version intentionally supports dry-run only."""

from __future__ import annotations

from typing import Protocol

from keyboardsync.models import ZoneFrame


class OutputBackend(Protocol):
    def send(self, frame: ZoneFrame) -> None:
        """Consume a computed frame without knowing how it was produced."""


class ConsoleDryRunBackend:
    """Print zone colors for inspection; this backend never touches HID."""

    def send(self, frame: ZoneFrame) -> None:
        colors = " ".join(color.hex for color in frame.colors)
        timestamp = frame.captured_at.astimezone().strftime("%H:%M:%S.%f")[:-3]
        print(f"{timestamp}  {colors}", flush=True)
