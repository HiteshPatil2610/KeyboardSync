"""Independent bottom-edge color sampling at full RGB output."""

from PIL import Image

from keyboardsync.capture import MonitorCapture
from keyboardsync.framing import PictureBounds
from keyboardsync.hue_analysis import DominantHueAnalyzer
from keyboardsync.models import RGB
from keyboardsync.patterns import COUNT
from keyboardsync.preview_capture import GdiPreviewCapture
from keyboardsync.smoothing import ExponentialSmoother

CELL = 12
SIZE = (COUNT * CELL, CELL)
WHITE = RGB(255, 255, 255)
STRIP_COUNTS = (24, 12, 8, 6)
BAND_FRACTION = 0.05


def full_color(color: RGB, fallback: RGB = WHITE) -> RGB:
    channels = (color.red, color.green, color.blue)
    peak = max(channels)
    if not peak:
        return fallback
    return RGB(*(round(channel * 255 / peak) for channel in channels))


def bottom_band(monitor):
    height = max(1, round(monitor["height"] * BAND_FRACTION))
    return dict(monitor, top=monitor["top"] + monitor["height"] - height, height=height)


class ZoneSync:
    def __init__(self, strips=COUNT):
        self.set_strips(strips)
        self.capture = None
        self.picture = PictureBounds()
        self.framing = "Auto"

    def set_strips(self, strips):
        if strips not in STRIP_COUNTS:
            raise ValueError("Unsupported strip count")
        # One vote and one smoothing history per physical group. Expand only
        # after filtering so even fades and black holds stay identical.
        self.group_size = COUNT // strips
        self.width = CELL * self.group_size
        self.analyzer = DominantHueAnalyzer(sample_size=(self.width, 1))
        self.smoother = ExponentialSmoother(alpha=0.2, deadband=3)
        self.previous = (WHITE,) * strips

    def start(self):
        monitor = MonitorCapture.list_monitors()[1]
        self.capture = GdiPreviewCapture(monitor, (SIZE[0], 180))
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
            x = image.width / band["width"]
            y = image.height / band["height"]
            # Mask the editor if it overlaps the picture.
            image.paste((0, 0, 0), (
                round((left - band["left"]) * x), round((top - band["top"]) * y),
                round((right - band["left"]) * x), round((bottom - band["top"]) * y),
            ))
        return self.analyze_screen(image, self.capture.monitor)

    def analyze_screen(self, image, monitor):
        left, top, right, bottom = self.picture.update(image)
        height = bottom - top
        if left or top:
            ratio = ((right - left) * monitor["width"] / image.width
                     / (height * monitor["height"] / image.height))
            self.framing = "16:9" if abs(ratio - 16/9) < 0.025 else f"{ratio:.2f}:1"
        else:
            self.framing = "Full screen"
        # Leave a small gap above detected bars for the player's seek line.
        inset = round(height * 0.02) if top else 0
        band = bottom_band(dict(top=top - inset, height=height))
        strip = image.crop((left, band["top"], right, bottom - inset))
        return self.analyze(strip.resize(SIZE, Image.Resampling.NEAREST))

    def analyze(self, image: Image.Image) -> tuple[RGB, ...]:
        if image.size != SIZE:
            raise ValueError("Unexpected zone sample dimensions")
        targets = []
        black = []
        # Collapse vertical detail before voting. Each strip contributes one
        # horizontal row and produces exactly one RGB for its entire lamp.
        row = image.resize((image.width, 1), Image.Resampling.BOX)
        for i, previous in enumerate(self.previous):
            cell = row.crop((i * self.width, 0, (i + 1) * self.width, 1))
            color = self.analyzer.analyze(cell).color
            black.append(color == RGB(0, 0, 0))
            targets.append(full_color(color, previous))
        # RGB blending itself can lower the peak during a color transition.
        filtered = self.smoother.apply(tuple(targets))
        self.previous = tuple(
            self.previous[i] if black[i] else full_color(color)
            for i, color in enumerate(filtered)
        )
        return tuple(color for color in self.previous for _ in range(self.group_size))
