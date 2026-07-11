"""Per-event state machine: debounce, edge-trigger, re-arm, and priority.

Consumes the priority-ordered detections list from CameraWorker: hand
detections come before face detections, and each detector already returns at
most one event, so `detections[0]` alone encodes the full "hand beats face,
first-detected-wins-within-category" priority rule. This module never looks
at landmarks — only (event, confidence) tuples.

Tracks a single active candidate across frames. It must be the top detection
for N consecutive frames to fire (default 5), fires once per appearance
(edge-triggered), and only re-arms — allowing that same event to fire again —
after N consecutive frames where it was not the top detection.
"""

from __future__ import annotations

import logging

from PyQt6.QtCore import QObject, pyqtSignal

logger = logging.getLogger(__name__)

STABLE_FRAMES = 5
ABSENT_FRAMES = 5


class GestureManager(QObject):
    """Debounces raw per-frame detections into edge-triggered events.

    Signals:
        event_triggered: emitted once per gesture "appearance", as (event, confidence).
    """

    event_triggered = pyqtSignal(str, float)

    def __init__(
        self,
        stable_frames: int = STABLE_FRAMES,
        absent_frames: int = ABSENT_FRAMES,
    ) -> None:
        super().__init__()
        self._stable_frames = stable_frames
        self._absent_frames = absent_frames

        self._stable_event: str | None = None
        self._stable_count = 0
        self._armed_event: str | None = None
        self._absent_count = 0

    def process(self, detections: list[tuple[str, float]]) -> None:
        """Feed one frame's priority-ordered detections into the state machine.

        `detections[0]`, if present, is this frame's candidate event — see the
        module docstring for why that alone is enough to encode priority.
        """
        current, confidence = detections[0] if detections else (None, 0.0)

        if current == self._stable_event:
            self._stable_count += 1
        else:
            self._stable_event = current
            self._stable_count = 1

        if current == self._armed_event:
            self._absent_count = 0
        elif self._armed_event is not None:
            self._absent_count += 1
            if self._absent_count >= self._absent_frames:
                self._armed_event = None
                self._absent_count = 0

        if (
            current is not None
            and self._stable_count >= self._stable_frames
            and current != self._armed_event
        ):
            self._armed_event = current
            self._absent_count = 0
            logger.info("TRIGGERED %s conf=%.2f", current, confidence)
            self.event_triggered.emit(current, confidence)
