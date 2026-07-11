"""Shared helpers: rolling FPS counter. Landmark math helpers arrive in Sessions 2–3."""

from __future__ import annotations

import time
from collections import deque


class FPSCounter:
    """Rolling-average FPS over the most recent `window` frame timestamps."""

    def __init__(self, window: int = 30) -> None:
        self._times: deque[float] = deque(maxlen=window)

    def tick(self) -> None:
        """Record that a frame was processed now."""
        self._times.append(time.monotonic())

    def fps(self) -> float:
        """Rolling-average FPS; 0.0 until at least two frames have been seen."""
        if len(self._times) < 2:
            return 0.0
        span = self._times[-1] - self._times[0]
        if span <= 0:
            return 0.0
        return (len(self._times) - 1) / span
