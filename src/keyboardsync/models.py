"""Small value types shared by the capture, policy, and output layers."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class RGB:
    red: int
    green: int
    blue: int

    def __post_init__(self) -> None:
        for channel in (self.red, self.green, self.blue):
            if not 0 <= channel <= 255:
                raise ValueError("RGB channel values must be between 0 and 255")

    @property
    def hex(self) -> str:
        return f"#{self.red:02X}{self.green:02X}{self.blue:02X}"


@dataclass(frozen=True, slots=True)
class ZoneFrame:
    """One color per logical keyboard zone, with its capture timestamp."""

    colors: tuple[RGB, ...]
    captured_at: datetime

    def __post_init__(self) -> None:
        if not self.colors:
            raise ValueError("A zone frame must contain at least one color")
