"""Time-based color patterns for the 24-zone picker."""

import colorsys
import math
import random

from keyboardsync.models import RGB

ANIMATED = ("Wave", "Random", "Comet", "Ocean", "Pulse")
STATIC = ("Rainbow", "Shuffle")
COUNT = 24


def _hue(hue: float, level: float = 1.0) -> RGB:
    return RGB(*(round(c * 255) for c in colorsys.hsv_to_rgb(hue % 1, 1, level)))


def pattern(name: str, seconds: float, seed: int = 0) -> tuple[RGB, ...]:
    """Return a frame independent of the timer's actual update rate."""
    if name in ("Wave", "Rainbow"):
        phase = seconds / 6 if name == "Wave" else 0
        return tuple(_hue(i / COUNT - phase) for i in range(COUNT))
    if name in ("Random", "Shuffle"):
        # Interpolate between repeatable palettes so lag never causes a flash.
        step, blend = divmod(seconds / 2 if name == "Random" else 0, 1)
        blend = blend * blend * (3 - 2 * blend)
        start = random.Random(seed + int(step))
        end = random.Random(seed + int(step) + 1)
        colors = []
        for _ in range(COUNT):
            hue = start.random()
            delta = (end.random() - hue + 0.5) % 1 - 0.5
            colors.append(_hue(hue + blend * delta))
        return tuple(colors)
    if name == "Comet":
        head = (seconds * 8) % COUNT
        return tuple(
            _hue(0.48 + i / 120, 0.04 + 0.96 * math.exp(-((head - i) % COUNT) / 3))
            for i in range(COUNT)
        )
    if name == "Ocean":
        return tuple(
            _hue(0.57 + 0.10 * math.sin(i / 4 - seconds),
                 0.66 + 0.34 * math.cos(i / 3 - seconds * 1.4))
            for i in range(COUNT)
        )
    if name == "Pulse":
        level = 0.58 + 0.42 * math.cos(math.tau * seconds / 4)
        return tuple(_hue(0.72 + i / 110, level) for i in range(COUNT))
    raise ValueError(f"Unknown pattern {name}")
