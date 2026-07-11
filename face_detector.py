"""Face expression detection via MediaPipe Face Mesh (legacy mp.solutions API).

One face, 640x480 BGR input. The 468 landmarks are converted to pixel
coordinates and fed to pure-geometry heuristics, all normalized by the
inter-ocular distance (outer eye corners) so thresholds are independent of face
size and distance from the camera:

- SMILE: the mouth corners lift above the lip-center line. A neutral or frowning
  mouth keeps its corners at or below centre; a smile raises them.
- SURPRISE: the inner lips open vertically AND the eyebrows are raised (brow far
  from the upper eyelid). Requiring both keeps a laughing open-mouth smile from
  being read as surprise.

A priority classifier returns at most one expression per frame as a
list[(event, confidence)] tuple. NEUTRAL is never emitted (internal reset state
only). Unlike the hand detector, Face Mesh gives no classification score, so
confidence is derived from how far the measurement sits past its threshold,
clamped to [0, 1]. The gesture manager (Session 4) consumes this list; this
module knows nothing about state, debouncing, or overlays.
"""

from __future__ import annotations

import logging
import math
import time

import cv2
import mediapipe as mp
import numpy as np

from events import SMILE, SURPRISE

logger = logging.getLogger(__name__)

# MediaPipe Face Mesh landmark indices (single source of truth for this module).
LEFT_EYE_OUTER, RIGHT_EYE_OUTER = 33, 263  # inter-ocular reference length
MOUTH_LEFT, MOUTH_RIGHT = 61, 291          # outer mouth corners
LIP_TOP, LIP_BOTTOM = 13, 14               # inner lip centre (upper / lower)
LEFT_BROW, RIGHT_BROW = 105, 334           # eyebrow centres
LEFT_EYE_TOP, RIGHT_EYE_TOP = 159, 386     # upper eyelids

# Thresholds, all normalized by inter-ocular distance. Anthropometric starting
# points; tune against DEBUG measurement logs from a live run (`--debug`).
# Brow-to-eyelid gap is ~0.17-0.20 neutral and ~0.28-0.33 raised on a real face
# (wide "shocked" eyes lift the eyelid toward the brow, shrinking the gap), so
# the threshold must sit inside that band — the original 0.42 was unreachable.
SMILE_LIFT_MIN = 0.04    # corner lift above lip centre to count as a smile
MOUTH_OPEN_MIN = 0.25    # inner-lip vertical gap to count as an open mouth
BROW_RAISE_MIN = 0.25    # brow -> eyelid gap to count as raised eyebrows

# Throttle for the per-frame DEBUG measurement log.
_METRICS_LOG_INTERVAL_S = 1.0

# Confidence saturates this far past the threshold (a fully clear expression).
_CONF_SPAN = 0.10


def _dist(a: np.ndarray, b: np.ndarray) -> float:
    """Euclidean distance between two 2D pixel points."""
    return float(math.hypot(a[0] - b[0], a[1] - b[1]))


def _confidence(value: float, threshold: float) -> float:
    """Map how far a measurement sits past its threshold onto [0, 1]."""
    return max(0.0, min(1.0, (value - threshold) / _CONF_SPAN))


def _measurements(pts: np.ndarray) -> tuple[float, float, float] | None:
    """Return (corner_lift, mouth_open, brow_raise) normalized by inter-ocular distance."""
    scale = _dist(pts[LEFT_EYE_OUTER], pts[RIGHT_EYE_OUTER])
    if scale <= 0:
        return None

    # Mouth-corner lift: positive when corners sit above the lip centre line.
    lip_center_y = (pts[LIP_TOP][1] + pts[LIP_BOTTOM][1]) / 2.0
    corner_y = (pts[MOUTH_LEFT][1] + pts[MOUTH_RIGHT][1]) / 2.0
    corner_lift = (lip_center_y - corner_y) / scale

    # Mouth openness and eyebrow raise, both normalized by inter-ocular distance.
    mouth_open = _dist(pts[LIP_TOP], pts[LIP_BOTTOM]) / scale
    brow_raise = (
        _dist(pts[LEFT_BROW], pts[LEFT_EYE_TOP])
        + _dist(pts[RIGHT_BROW], pts[RIGHT_EYE_TOP])
    ) / (2.0 * scale)
    return corner_lift, mouth_open, brow_raise


def _classify(pts: np.ndarray) -> tuple[str, float] | None:
    """Map facial geometry to a single expression + confidence, or None."""
    measured = _measurements(pts)
    if measured is None:
        return None
    corner_lift, mouth_open, brow_raise = measured

    # SURPRISE is checked first: its two-signal test (open mouth + raised brows)
    # is more specific than the single-signal smile test.
    if mouth_open > MOUTH_OPEN_MIN and brow_raise > BROW_RAISE_MIN:
        conf = min(
            _confidence(mouth_open, MOUTH_OPEN_MIN),
            _confidence(brow_raise, BROW_RAISE_MIN),
        )
        return SURPRISE, conf
    if corner_lift > SMILE_LIFT_MIN:
        return SMILE, _confidence(corner_lift, SMILE_LIFT_MIN)
    return None


class FaceDetector:
    """Detects one face and classifies it into a single expression per frame."""

    def __init__(
        self,
        min_detection_confidence: float = 0.6,
        min_tracking_confidence: float = 0.6,
    ) -> None:
        self._face_mesh = mp.solutions.face_mesh.FaceMesh(
            static_image_mode=False,
            max_num_faces=1,
            refine_landmarks=False,
            min_detection_confidence=min_detection_confidence,
            min_tracking_confidence=min_tracking_confidence,
        )
        self._last_metrics_log = 0.0

    def detect(self, frame_bgr: np.ndarray) -> list[tuple[str, float]]:
        """Return [(expression, confidence)] for the detected face, or [] if none."""
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        results = self._face_mesh.process(rgb)
        if not results.multi_face_landmarks:
            return []

        landmarks = results.multi_face_landmarks[0].landmark
        height, width = frame_bgr.shape[0], frame_bgr.shape[1]
        pts = np.array(
            [(lm.x * width, lm.y * height) for lm in landmarks], dtype=np.float32
        )

        self._log_metrics(pts)
        result = _classify(pts)
        if result is None:
            return []
        return [result]

    def _log_metrics(self, pts: np.ndarray) -> None:
        """DEBUG-log raw measurements (throttled) so thresholds can be tuned live."""
        if not logger.isEnabledFor(logging.DEBUG):
            return
        now = time.monotonic()
        if now - self._last_metrics_log < _METRICS_LOG_INTERVAL_S:
            return
        measured = _measurements(pts)
        if measured is None:
            return
        corner_lift, mouth_open, brow_raise = measured
        logger.debug(
            "face metrics: corner_lift=%.3f (SMILE>%.2f) mouth_open=%.3f (>%.2f) "
            "brow_raise=%.3f (>%.2f for SURPRISE)",
            corner_lift, SMILE_LIFT_MIN, mouth_open, MOUTH_OPEN_MIN,
            brow_raise, BROW_RAISE_MIN,
        )
        self._last_metrics_log = now

    def close(self) -> None:
        """Release MediaPipe resources. Call from the thread that created it."""
        self._face_mesh.close()
