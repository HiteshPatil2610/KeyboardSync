"""Connect capture frames to the selected color policy and output backend."""

from __future__ import annotations

from datetime import datetime, timezone

from PIL import Image

from keyboardsync.backend import OutputBackend
from keyboardsync.models import RGB, ZoneFrame
from keyboardsync.policies import ColorPolicy
from keyboardsync.smoothing import ExponentialSmoother


class ColorPipeline:
    def __init__(
        self,
        policy: ColorPolicy,
        output: OutputBackend,
        zone_count: int = 24,
        smoothing: float = 0.35,
        color_deadband: int = 3,
    ) -> None:
        if zone_count < 1:
            raise ValueError("zone_count must be positive")
        self.policy = policy
        self.output = output
        self.zone_count = zone_count
        self.smoother = ExponentialSmoother(smoothing, deadband=color_deadband)
        self._last_sent_colors: tuple[RGB, ...] | None = None

    def process(self, image: Image.Image) -> ZoneFrame:
        colors = self.policy.analyze(image, self.zone_count)
        if len(colors) != self.zone_count:
            raise ValueError(
                f"Policy returned {len(colors)} colors; expected {self.zone_count}"
            )
        frame = ZoneFrame(
            colors=self.smoother.apply(colors),
            captured_at=datetime.now(timezone.utc),
        )
        if frame.colors != self._last_sent_colors:
            self.output.send(frame)
            self._last_sent_colors = frame.colors
        return frame
