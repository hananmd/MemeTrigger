"""Hand gesture detection via MediaPipe Hands (legacy mp.solutions API).

One hand, 640x480 BGR input. Landmarks are converted to pixel coordinates and
fed to pure-geometry heuristics:

- A non-thumb finger is *extended* when its tip is farther from the wrist than
  its PIP joint (rotation-tolerant: a curled tip folds back toward the palm).
- The thumb is *extended* when its tip sits farther from the index knuckle than
  its own MCP (a tucked thumb collapses toward the palm).
- OK_SIGN uses a thumb-index tip pinch, normalized by hand size so the
  threshold is scale-independent.

A priority classifier returns at most one gesture per frame as a
list[(event, confidence)] tuple, where confidence is MediaPipe's handedness
score. The gesture manager (Session 4) consumes this list; this module knows
nothing about state, debouncing, or overlays.
"""

from __future__ import annotations

import logging
import math

import cv2
import mediapipe as mp
import numpy as np

from events import CALL_ME, OK_SIGN, OPEN_PALM, PEACE, POINT_UP, THUMBS_UP

logger = logging.getLogger(__name__)

# MediaPipe hand landmark indices (single source of truth for this module).
WRIST = 0
THUMB_MCP, THUMB_IP, THUMB_TIP = 2, 3, 4
INDEX_MCP, INDEX_PIP, INDEX_TIP = 5, 6, 8
MIDDLE_MCP, MIDDLE_PIP, MIDDLE_TIP = 9, 10, 12
RING_MCP, RING_PIP, RING_TIP = 13, 14, 16
PINKY_MCP, PINKY_PIP, PINKY_TIP = 17, 18, 20

# OK_SIGN fires when thumb-tip/index-tip gap is below this fraction of hand size
# (wrist -> middle-finger knuckle). Tunable; larger is more permissive.
OK_PINCH_RATIO = 0.35


def _dist(a: np.ndarray, b: np.ndarray) -> float:
    """Euclidean distance between two 2D pixel points."""
    return float(math.hypot(a[0] - b[0], a[1] - b[1]))


def _finger_extended(pts: np.ndarray, tip: int, pip: int) -> bool:
    """True when a non-thumb finger is extended (tip farther from wrist than PIP)."""
    return _dist(pts[tip], pts[WRIST]) > _dist(pts[pip], pts[WRIST])


def _thumb_extended(pts: np.ndarray) -> bool:
    """True when the thumb sticks out (tip farther from wrist than its MCP)."""
    return _dist(pts[THUMB_TIP], pts[WRIST]) > _dist(pts[THUMB_MCP], pts[WRIST])


def _thumb_points_up(pts: np.ndarray) -> bool:
    """True when the thumb tip is the topmost point (smaller y = higher in image)."""
    return pts[THUMB_TIP][1] < pts[WRIST][1] and pts[THUMB_TIP][1] < pts[INDEX_MCP][1]


def _index_points_up(pts: np.ndarray) -> bool:
    """True when the index tip is above both the wrist and its own knuckle."""
    return pts[INDEX_TIP][1] < pts[WRIST][1] and pts[INDEX_TIP][1] < pts[INDEX_MCP][1]


def _hand_scale(pts: np.ndarray) -> float:
    """Reference length (wrist -> middle-finger knuckle) for scale-free thresholds."""
    return _dist(pts[WRIST], pts[MIDDLE_MCP])


def _classify(pts: np.ndarray) -> str | None:
    """Map finger-extension states to a single gesture, or None."""
    index = _finger_extended(pts, INDEX_TIP, INDEX_PIP)
    middle = _finger_extended(pts, MIDDLE_TIP, MIDDLE_PIP)
    ring = _finger_extended(pts, RING_TIP, RING_PIP)
    pinky = _finger_extended(pts, PINKY_TIP, PINKY_PIP)
    thumb = _thumb_extended(pts)

    scale = _hand_scale(pts)
    pinched = scale > 0 and _dist(pts[THUMB_TIP], pts[INDEX_TIP]) < OK_PINCH_RATIO * scale

    # Priority order matters: OK_SIGN first (its pinch curls the index, so it
    # can't collide with PEACE/OPEN_PALM), then most-to-least fingers. Each
    # remaining pattern requires a distinct extended-finger set, so order among
    # them is not load-bearing.
    if pinched and middle and ring and pinky:
        return OK_SIGN
    if thumb and index and middle and ring and pinky:
        return OPEN_PALM
    if index and middle and not ring and not pinky:
        return PEACE
    if index and _index_points_up(pts) and not middle and not ring and not pinky and not pinched:
        return POINT_UP
    if thumb and pinky and not (index or middle or ring):
        return CALL_ME
    if thumb and _thumb_points_up(pts) and not (index or middle or ring or pinky):
        return THUMBS_UP
    return None


class HandDetector:
    """Detects one hand and classifies it into a single gesture per frame."""

    def __init__(
        self,
        min_detection_confidence: float = 0.6,
        min_tracking_confidence: float = 0.6,
    ) -> None:
        self._hands = mp.solutions.hands.Hands(
            static_image_mode=False,
            max_num_hands=1,
            model_complexity=0,
            min_detection_confidence=min_detection_confidence,
            min_tracking_confidence=min_tracking_confidence,
        )

    def detect(self, frame_bgr: np.ndarray) -> list[tuple[str, float]]:
        """Return [(gesture, confidence)] for the detected hand, or [] if none."""
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        results = self._hands.process(rgb)
        if not results.multi_hand_landmarks:
            return []

        landmarks = results.multi_hand_landmarks[0].landmark
        height, width = frame_bgr.shape[0], frame_bgr.shape[1]
        pts = np.array([(lm.x * width, lm.y * height) for lm in landmarks], dtype=np.float32)

        gesture = _classify(pts)
        if gesture is None:
            return []
        return [(gesture, self._confidence(results))]

    @staticmethod
    def _confidence(results: object) -> float:
        """MediaPipe's handedness classification score, or 1.0 if unavailable."""
        handedness = getattr(results, "multi_handedness", None)
        if handedness:
            return float(handedness[0].classification[0].score)
        return 1.0

    def close(self) -> None:
        """Release MediaPipe resources. Call from the thread that created it."""
        self._hands.close()
