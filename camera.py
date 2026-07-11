"""Webcam capture worker.

Owns cv2.VideoCapture entirely on a background QThread: reads frames,
downscales them to 640x480, and emits them via pyqtSignal. Logs a rolling
FPS average once per second. Never touches the UI directly.
"""

from __future__ import annotations

import logging
import time

import cv2
import numpy as np
from PyQt6.QtCore import QThread, pyqtSignal

from utils import FPSCounter

logger = logging.getLogger(__name__)

FRAME_WIDTH = 640
FRAME_HEIGHT = 480
FPS_LOG_INTERVAL_S = 1.0


class CameraWorker(QThread):
    """Captures webcam frames on a background thread.

    Signals:
        frame_ready: BGR frame (numpy array) downscaled to 640x480.
        error: human-readable message when the camera cannot be used.
    """

    frame_ready = pyqtSignal(np.ndarray)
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

        self._running = True
        last_fps_log = time.monotonic()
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

                now = time.monotonic()
                if now - last_fps_log >= FPS_LOG_INTERVAL_S:
                    logger.info("FPS (rolling avg): %.1f", self._fps.fps())
                    last_fps_log = now
        finally:
            capture.release()

    def stop(self, timeout_ms: int = 2000) -> None:
        """Ask the capture loop to end and wait for the thread to finish."""
        self._running = False
        self.wait(timeout_ms)
