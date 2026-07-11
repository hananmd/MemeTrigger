"""Webcam capture worker.

Owns cv2.VideoCapture entirely on a background QThread: reads frames,
downscales them to 640x480, runs hand and face detection, and emits frames and
detections via pyqtSignal. Hand detections come first in the list (hands beat
faces in priority — see gesture_manager, Session 4). Logs a rolling FPS average
once per second. Never touches the UI directly.
"""

from __future__ import annotations

import logging
import time

import cv2
import numpy as np
from PyQt6.QtCore import QThread, pyqtSignal

from face_detector import FaceDetector
from hand_detector import HandDetector
from utils import FPSCounter

logger = logging.getLogger(__name__)

FRAME_WIDTH = 640
FRAME_HEIGHT = 480
FPS_LOG_INTERVAL_S = 1.0


class CameraWorker(QThread):
    """Captures webcam frames and runs detection on a background thread.

    Signals:
        frame_ready: BGR frame (numpy array) downscaled to 640x480.
        detections: list of (event, confidence) tuples for the current frame.
        error: human-readable message when the camera cannot be used.
    """

    frame_ready = pyqtSignal(np.ndarray)
    detections = pyqtSignal(list)
    error = pyqtSignal(str)

    def __init__(self, camera_index: int = 0) -> None:
        super().__init__()
        self._camera_index = camera_index
        self._running = False
        self._fps = FPSCounter()

    def run(self) -> None:
        capture = cv2.VideoCapture(self._camera_index)
        if not capture.isOpened():
            self.error.emit(f"Cannot open webcam (index {self._camera_index}).")
            return

        # MediaPipe objects must be created and used on one thread — this one.
        hand_detector = HandDetector()
        face_detector = FaceDetector()
        self._running = True
        last_fps_log = time.monotonic()
        last_logged: str | None = None
        try:
            while self._running:
                ok, frame = capture.read()
                if not ok:
                    self.error.emit("Webcam frame read failed; stopping capture.")
                    break
                if frame.shape[1] != FRAME_WIDTH or frame.shape[0] != FRAME_HEIGHT:
                    frame = cv2.resize(frame, (FRAME_WIDTH, FRAME_HEIGHT))
                self._fps.tick()
                self.frame_ready.emit(frame)

                # Hands first: they win priority over faces (see gesture_manager).
                detections = hand_detector.detect(frame) + face_detector.detect(frame)
                self.detections.emit(detections)
                last_logged = self._log_detections(detections, last_logged)

                now = time.monotonic()
                if now - last_fps_log >= FPS_LOG_INTERVAL_S:
                    logger.info("FPS (rolling avg): %.1f", self._fps.fps())
                    last_fps_log = now
        finally:
            hand_detector.close()
            face_detector.close()
            capture.release()

    @staticmethod
    def _log_detections(
        detections: list[tuple[str, float]], last_logged: str | None
    ) -> str | None:
        """Log a detection only when the top event changes, to keep the console readable.

        Reports the highest-priority detection (hands sort before faces). This is
        change-detection for legibility, NOT the debounce state machine — that
        (N-frame stability + edge-triggering) arrives in Session 4.
        """
        current = detections[0][0] if detections else None
        if current == last_logged:
            return last_logged
        if current is not None:
            logger.info("detected: %s conf=%.2f", current, detections[0][1])
        return current

    def stop(self, timeout_ms: int = 2000) -> None:
        """Ask the capture loop to end and wait for the thread to finish."""
        self._running = False
        self.wait(timeout_ms)
