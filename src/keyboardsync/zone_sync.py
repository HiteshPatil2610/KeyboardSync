"""Independent bottom-edge color sampling at full RGB output."""

from PIL import Image

from keyboardsync.capture import MonitorCapture
from keyboardsync.hue_analysis import DominantHueAnalyzer
from keyboardsync.models import RGB
from keyboardsync.patterns import COUNT
from keyboardsync.preview_capture import GdiPreviewCapture
from keyboardsync.smoothing import ExponentialSmoother

CELL = 12
SIZE = (COUNT * CELL, CELL)
WHITE = RGB(255, 255, 255)


def full_color(color: RGB, fallback: RGB = WHITE) -> RGB:
    channels = (color.red, color.green, color.blue)
    peak = max(channels)
    if not peak:
        return fallback
    return RGB(*(round(channel * 255 / peak) for channel in channels))


def bottom_band(monitor):
    height = max(1, round(monitor["height"] / 8))
    return dict(monitor, top=monitor["top"] + monitor["height"] - height, height=height)


class ZoneSync:
    def __init__(self):
        self.analyzer = DominantHueAnalyzer(sample_size=(CELL, CELL))
        self.smoother = ExponentialSmoother(alpha=0.2, deadband=3)
        self.previous = (WHITE,) * COUNT
        self.capture = None

    def start(self):
        band = bottom_band(MonitorCapture.list_monitors()[1])
        self.capture = GdiPreviewCapture(band, SIZE)
        self.capture.__enter__()

    def close(self):
        if self.capture is not None:
            self.capture.close()
            self.capture = None

    def sample(self, root):
        image = self.capture.grab()
        if root.winfo_viewable():
            from keyboardsync.preview import _native_window_bounds

            left, top, right, bottom = _native_window_bounds(root)
            band = self.capture.monitor
            x = SIZE[0] / band["width"]
            y = SIZE[1] / band["height"]
            # Mask the editor if it overlaps the band. Black casts no hue vote.
            image.paste((0, 0, 0), (
                round((left - band["left"]) * x), round((top - band["top"]) * y),
                round((right - band["left"]) * x), round((bottom - band["top"]) * y),
            ))
        return self.analyze(image)

    def analyze(self, image: Image.Image) -> tuple[RGB, ...]:
        if image.size != SIZE:
            raise ValueError("Unexpected zone sample dimensions")
        targets = []
        black = []
        for i, previous in enumerate(self.previous):
            cell = image.crop((i * CELL, 0, (i + 1) * CELL, CELL))
            color = self.analyzer.analyze(cell).color
            black.append(color == RGB(0, 0, 0))
            targets.append(full_color(color, previous))
        # RGB blending itself can lower the peak during a color transition.
        filtered = self.smoother.apply(tuple(targets))
        self.previous = tuple(
            self.previous[i] if black[i] else full_color(color)
            for i, color in enumerate(filtered)
        )
        return self.previous
