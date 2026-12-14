"""Connect capture frames to the selected color policy and output backend."""

from __future__ import annotations

from datetime import datetime, timezone

from PIL import Image

from keyboardsync.backend import OutputBackend
from keyboardsync.models import ZoneFrame
from keyboardsync.policies import ColorPolicy
from keyboardsync.smoothing import ExponentialSmoother


class ColorPipeline:
    def __init__(
        self,
        policy: ColorPolicy,
        output: OutputBackend,
        zone_count: int = 24,
        smoothing: float = 0.15,
    ) -> None:
        if zone_count < 1:
            raise ValueError("zone_count must be positive")
        self.policy = policy
        self.output = output
        self.zone_count = zone_count
        self.smoother = ExponentialSmoother(smoothing)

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
        self.output.send(frame)
        return frame
