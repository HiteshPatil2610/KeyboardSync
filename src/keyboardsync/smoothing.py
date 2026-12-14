"""Temporal smoothing for sequences of zone colors."""

from __future__ import annotations

from keyboardsync.models import RGB


class ExponentialSmoother:
    """Smooth color motion and ignore tiny output changes (RGB deadband)."""

    def __init__(self, alpha: float = 0.35, deadband: int = 3) -> None:
        if not 0.0 <= alpha <= 1.0:
            raise ValueError("alpha must be between 0 and 1")
        if not 0 <= deadband <= 255:
            raise ValueError("deadband must be between 0 and 255")
        self.alpha = alpha
        self.deadband = deadband
        self._filtered: tuple[tuple[float, float, float], ...] | None = None
        self._output: tuple[RGB, ...] | None = None

    def apply(self, colors: tuple[RGB, ...]) -> tuple[RGB, ...]:
        if (
            self._filtered is None
            or self._output is None
            or len(self._filtered) != len(colors)
        ):
            self._filtered = tuple(
                (float(color.red), float(color.green), float(color.blue))
                for color in colors
            )
            self._output = colors
            return colors

        filtered = tuple(
            (
                old[0] + self.alpha * (new.red - old[0]),
                old[1] + self.alpha * (new.green - old[1]),
                old[2] + self.alpha * (new.blue - old[2]),
            )
            for old, new in zip(self._filtered, colors, strict=True)
        )
        output: list[RGB] = []
        for prior, value in zip(self._output, filtered, strict=True):
            candidate = RGB(round(value[0]), round(value[1]), round(value[2]))
            delta = max(
                abs(candidate.red - prior.red),
                abs(candidate.green - prior.green),
                abs(candidate.blue - prior.blue),
            )
            output.append(prior if delta < self.deadband else candidate)

        self._filtered = filtered
        self._output = tuple(output)
        return self._output
