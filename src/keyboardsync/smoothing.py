"""Temporal smoothing for sequences of zone colors."""

from __future__ import annotations

from keyboardsync.models import RGB


class ExponentialSmoother:
    """Blend new colors with the prior frame using an adjustable alpha."""

    def __init__(self, alpha: float = 0.15) -> None:
        if not 0.0 <= alpha <= 1.0:
            raise ValueError("alpha must be between 0 and 1")
        self.alpha = alpha
        self._previous: tuple[RGB, ...] | None = None

    def apply(self, colors: tuple[RGB, ...]) -> tuple[RGB, ...]:
        if self._previous is None or len(self._previous) != len(colors):
            self._previous = colors
            return colors

        blended = tuple(
            RGB(
                self._blend(old.red, new.red),
                self._blend(old.green, new.green),
                self._blend(old.blue, new.blue),
            )
            for old, new in zip(self._previous, colors, strict=True)
        )
        self._previous = blended
        return blended

    def _blend(self, old: int, new: int) -> int:
        return round(old * (1.0 - self.alpha) + new * self.alpha)
