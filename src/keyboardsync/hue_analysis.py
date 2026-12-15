"""Lightweight dominant-hue analysis for whole-screen previews."""

from __future__ import annotations

from dataclasses import dataclass
import math
import struct
from typing import Literal

from PIL import Image

from keyboardsync.models import RGB


@dataclass(frozen=True, slots=True)
class HueAnalysis:
    """One representative screen color and histogram confidence details."""

    color: RGB
    hue_degrees: int | None
    histogram_share: float
    chromatic_coverage: float
    white_coverage: float
    kind: Literal["hue", "white", "average"]
    dark_coverage: float = 0.0

    @property
    def brightness(self) -> float:
        """Full through 10% darkness, linear fade to 10% at 85% darkness."""
        if self.dark_coverage <= 0.10:
            return 1.0
        if self.dark_coverage >= 0.85:
            return 0.10
        fraction = (self.dark_coverage - 0.10) / (0.85 - 0.10)
        return round(1.0 - 0.90 * fraction, 6)

    def keyboard_color(self, previous: RGB | None = None) -> RGB:
        """Scale RGB together, retaining a visible hue on a fully black frame."""
        color = self.color
        if color == RGB(0, 0, 0):
            color = previous or RGB(255, 255, 255)
        channels = (color.red, color.green, color.blue)
        peak = max(channels)
        if not peak:
            return RGB(26, 26, 26)
        scale = max(self.brightness, 26 / peak)
        return RGB(*(round(channel * scale) for channel in channels))


class DominantHueAnalyzer:
    """Select the strongest hue cluster or bright neutral from a screen image.

    Each sample's histogram weight is saturation squared times brightness. This
    lets vivid, visible colors contribute more than gray, black, or dim pixels.
    Near-white pixels get their own bright-neutral bin so white can be selected
    without treating ordinary gray or black as a hue. The winning hue bin
    includes its neighbors to avoid hue-bin edge flicker. An optional rectangle
    excludes the on-screen preview window.
    """

    def __init__(
        self,
        sample_size: tuple[int, int] = (96, 54),
        min_saturation: int = 48,
        min_value: int = 24,
        hue_bin_count: int = 36,
    ) -> None:
        if min(sample_size) < 1:
            raise ValueError("sample_size values must be positive")
        if not 0 <= min_saturation <= 255:
            raise ValueError("min_saturation must be between 0 and 255")
        if not 0 <= min_value <= 255:
            raise ValueError("min_value must be between 0 and 255")
        if hue_bin_count < 4:
            raise ValueError("hue_bin_count must be at least 4")
        self.sample_size = sample_size
        self.min_saturation = min_saturation
        self.min_value = min_value
        self.hue_bin_count = hue_bin_count

    def analyze(
        self,
        image: Image.Image,
        exclude_rect: tuple[int, int, int, int] | None = None,
        coordinate_size: tuple[int, int] | None = None,
    ) -> HueAnalysis:
        """Analyze a full monitor image, optionally masking a pixel rectangle.

        ``exclude_rect`` uses coordinates relative to the original image and
        follows the ``(left, top, right, bottom)`` convention. ``coordinate_size``
        gives the source monitor dimensions when ``image`` is already sampled.
        """
        if image.width < 1 or image.height < 1:
            raise ValueError("cannot analyze an empty image")

        sample = image.convert("RGB")
        sample.thumbnail(self.sample_size, Image.Resampling.BOX)
        width, height = sample.size
        original_width, original_height = coordinate_size or image.size
        if original_width < 1 or original_height < 1:
            raise ValueError("coordinate_size values must be positive")
        rgb_data = sample.tobytes()
        hsv_data = sample.convert("HSV").tobytes()

        masked = self._scaled_exclusion(
            exclude_rect,
            original_width,
            original_height,
            width,
            height,
        )
        histogram = [0] * self.hue_bin_count
        selected_pixels: list[tuple[int, RGB, int, int]] = []
        white_pixels: list[tuple[RGB, int]] = []
        white_weight = 0
        visible_count = 0
        chromatic_count = 0
        white_count = 0
        dark_weight = 0
        total_red = total_green = total_blue = 0

        rgb_pixels = struct.iter_unpack("BBB", rgb_data)
        hsv_pixels = struct.iter_unpack("BBB", hsv_data)
        for index, (rgb, hsv) in enumerate(
            zip(rgb_pixels, hsv_pixels, strict=True)
        ):
            x = index % width
            y = index // width
            if masked is not None and (
                masked[0] <= x < masked[2] and masked[1] <= y < masked[3]
            ):
                continue

            visible_count += 1
            red, green, blue = rgb
            total_red += red
            total_green += green
            total_blue += blue
            hue, saturation, value = hsv
            # Count black and charcoal fully. Fade the contribution to zero
            # by V=80 so small changes near the threshold don't toggle dimming.
            if value < 80:
                dark_weight += min(40, 80 - value)
            if value < self.min_value:
                continue
            if saturation <= 16 and value >= 200:
                weight = 255 * 255 * value
                white_weight += weight
                white_pixels.append((RGB(red, green, blue), weight))
                white_count += 1
                continue
            if saturation < self.min_saturation:
                continue

            bin_index = min(
                self.hue_bin_count - 1,
                hue * self.hue_bin_count // 256,
            )
            weight = saturation * saturation * value
            histogram[bin_index] += weight
            selected_pixels.append(
                (bin_index, RGB(red, green, blue), hue, weight)
            )
            chromatic_count += 1

        if visible_count == 0:
            raise ValueError("the excluded area covers the whole screen sample")

        coverage = chromatic_count / visible_count
        white_coverage = white_count / visible_count
        dark_coverage = dark_weight / (40 * visible_count)
        total_weight = sum(histogram) + white_weight
        if total_weight == 0:
            return HueAnalysis(
                color=RGB(
                    round(total_red / visible_count),
                    round(total_green / visible_count),
                    round(total_blue / visible_count),
                ),
                hue_degrees=None,
                histogram_share=0.0,
                chromatic_coverage=coverage,
                white_coverage=white_coverage,
                kind="average",
                dark_coverage=dark_coverage,
            )

        neighborhood = 1
        scores = [
            sum(
                histogram[(bin_index + offset) % self.hue_bin_count]
                for offset in range(-neighborhood, neighborhood + 1)
            )
            for bin_index in range(self.hue_bin_count)
        ]
        winner = max(range(self.hue_bin_count), key=scores.__getitem__)
        if white_weight >= scores[winner]:
            red = sum(pixel.red * weight for pixel, weight in white_pixels)
            green = sum(pixel.green * weight for pixel, weight in white_pixels)
            blue = sum(pixel.blue * weight for pixel, weight in white_pixels)
            return HueAnalysis(
                color=RGB(
                    round(red / white_weight),
                    round(green / white_weight),
                    round(blue / white_weight),
                ),
                hue_degrees=None,
                histogram_share=white_weight / total_weight,
                chromatic_coverage=coverage,
                white_coverage=white_coverage,
                kind="white",
                dark_coverage=dark_coverage,
            )

        contributors = [
            pixel
            for pixel in selected_pixels
            if min(
                (pixel[0] - winner) % self.hue_bin_count,
                (winner - pixel[0]) % self.hue_bin_count,
            )
            <= neighborhood
        ]
        cluster_weight = sum(pixel[3] for pixel in contributors)
        red = sum(pixel[1].red * pixel[3] for pixel in contributors)
        green = sum(pixel[1].green * pixel[3] for pixel in contributors)
        blue = sum(pixel[1].blue * pixel[3] for pixel in contributors)
        hue_x = sum(
            math.cos(pixel[2] * 2 * math.pi / 256) * pixel[3]
            for pixel in contributors
        )
        hue_y = sum(
            math.sin(pixel[2] * 2 * math.pi / 256) * pixel[3]
            for pixel in contributors
        )
        hue_degrees = round(math.degrees(math.atan2(hue_y, hue_x)) % 360)

        return HueAnalysis(
            color=RGB(
                round(red / cluster_weight),
                round(green / cluster_weight),
                round(blue / cluster_weight),
            ),
            hue_degrees=hue_degrees,
            histogram_share=cluster_weight / total_weight,
            chromatic_coverage=coverage,
            white_coverage=white_coverage,
            kind="hue",
            dark_coverage=dark_coverage,
        )

    @staticmethod
    def _scaled_exclusion(
        rect: tuple[int, int, int, int] | None,
        original_width: int,
        original_height: int,
        sample_width: int,
        sample_height: int,
    ) -> tuple[int, int, int, int] | None:
        if rect is None:
            return None
        if len(rect) != 4:
            raise ValueError("exclude_rect must contain four coordinates")

        left, top, right, bottom = rect
        scaled = (
            math.floor(left * sample_width / original_width),
            math.floor(top * sample_height / original_height),
            math.ceil(right * sample_width / original_width),
            math.ceil(bottom * sample_height / original_height),
        )
        return (
            max(0, min(sample_width, scaled[0])),
            max(0, min(sample_height, scaled[1])),
            max(0, min(sample_width, scaled[2])),
            max(0, min(sample_height, scaled[3])),
        )
