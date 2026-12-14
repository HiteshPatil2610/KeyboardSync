"""Replaceable rules that turn a screen frame into per-zone colors."""

from __future__ import annotations

from collections import Counter
from typing import Literal, Protocol

from PIL import Image, ImageStat

from keyboardsync.models import RGB

Picker = Literal["dominant", "average"]


class ColorPolicy(Protocol):
    def analyze(self, frame: Image.Image, zone_count: int) -> tuple[RGB, ...]:
        """Return exactly one RGB value for each logical keyboard zone."""


class SolidColorPolicy:
    """Return one explicitly chosen color for every zone."""

    def __init__(self, color: RGB) -> None:
        self.color = color

    def analyze(self, frame: Image.Image, zone_count: int) -> tuple[RGB, ...]:
        if zone_count < 1:
            raise ValueError("zone_count must be positive")
        return (self.color,) * zone_count


def _average_color(image: Image.Image) -> RGB:
    mean = ImageStat.Stat(image.convert("RGB")).mean
    return RGB(*(round(channel) for channel in mean[:3]))


def _dominant_color(image: Image.Image) -> RGB:
    """Return the average color of the most frequent 4-bit RGB color bin."""
    sample = image.convert("RGB")
    pixels = list(sample.getdata())
    if not pixels:
        return RGB(0, 0, 0)

    bins = [(red >> 4, green >> 4, blue >> 4) for red, green, blue in pixels]
    winner, _ = Counter(bins).most_common(1)[0]
    matching = [
        pixel
        for pixel, color_bin in zip(pixels, bins, strict=True)
        if color_bin == winner
    ]
    count = len(matching)
    return RGB(
        round(sum(pixel[0] for pixel in matching) / count),
        round(sum(pixel[1] for pixel in matching) / count),
        round(sum(pixel[2] for pixel in matching) / count),
    )


class BottomBandPolicy:
    """Sample one full-height vertical strip per zone, from left to right."""

    def __init__(
        self,
        band_fraction: float = 0.125,
        picker: Picker = "average",
        reverse_zones: bool = False,
    ) -> None:
        if not 0.10 <= band_fraction <= 0.15:
            raise ValueError("band_fraction must be between 0.10 and 0.15")
        if picker not in ("dominant", "average"):
            raise ValueError("picker must be 'dominant' or 'average'")
        self.band_fraction = band_fraction
        self.picker = picker
        self.reverse_zones = reverse_zones

    def analyze(self, frame: Image.Image, zone_count: int) -> tuple[RGB, ...]:
        if zone_count < 1:
            raise ValueError("zone_count must be positive")
        width, height = frame.size
        if width < zone_count or height < 1:
            raise ValueError("The captured screen is too small for the requested zones")

        band_height = max(1, round(height * self.band_fraction))
        band_top = height - band_height
        picker = _dominant_color if self.picker == "dominant" else _average_color
        colors: list[RGB] = []

        for zone in range(zone_count):
            left = round(width * zone / zone_count)
            right = round(width * (zone + 1) / zone_count)
            cell = frame.crop((left, band_top, right, height))

            # Reduce analysis cost while retaining the cell's overall color.
            sample_width = 32
            sample_height = max(
                16, min(96, round(cell.height * sample_width / cell.width))
            )
            sample = cell.convert("RGB").resize(
                (sample_width, sample_height), Image.Resampling.BOX
            )
            colors.append(picker(sample))

        if self.reverse_zones:
            colors.reverse()
        return tuple(colors)


class BottomBandUniformPolicy:
    """Average the bottom screen band once and repeat its color for every zone."""

    def __init__(
        self,
        band_fraction: float = 0.125,
        picker: Picker = "average",
    ) -> None:
        if not 0.10 <= band_fraction <= 0.15:
            raise ValueError("band_fraction must be between 0.10 and 0.15")
        if picker not in ("dominant", "average"):
            raise ValueError("picker must be 'dominant' or 'average'")
        self.band_fraction = band_fraction
        self.picker = picker

    def analyze(self, frame: Image.Image, zone_count: int) -> tuple[RGB, ...]:
        if zone_count < 1:
            raise ValueError("zone_count must be positive")
        width, height = frame.size
        if width < 1 or height < 1:
            raise ValueError("The captured screen is too small to analyze")

        band_height = max(1, round(height * self.band_fraction))
        band = frame.crop((0, height - band_height, width, height))
        sample_width = 96
        sample_height = max(
            16, min(96, round(band.height * sample_width / band.width))
        )
        sample = band.convert("RGB").resize(
            (sample_width, sample_height), Image.Resampling.BOX
        )
        picker = _dominant_color if self.picker == "dominant" else _average_color
        color = picker(sample)
        return (color,) * zone_count


class UniformAveragePolicy:
    """Average a reduced full-screen sample and apply it to every zone."""

    def analyze(self, frame: Image.Image, zone_count: int) -> tuple[RGB, ...]:
        if zone_count < 1:
            raise ValueError("zone_count must be positive")
        sample = frame.convert("RGB").resize((48, 27), Image.Resampling.BOX)
        color = _average_color(sample)
        return (color,) * zone_count


def create_policy(
    name: str,
    band_fraction: float = 0.125,
    picker: Picker = "average",
    reverse_zones: bool = False,
) -> ColorPolicy:
    if name == "bottom-band":
        return BottomBandPolicy(
            band_fraction=band_fraction,
            picker=picker,
            reverse_zones=reverse_zones,
        )
    if name == "bottom-uniform":
        return BottomBandUniformPolicy(
            band_fraction=band_fraction,
            picker=picker,
        )
    if name == "uniform":
        return UniformAveragePolicy()
    raise ValueError(
        "Unknown policy; choose from: bottom-band, bottom-uniform, uniform"
    )
