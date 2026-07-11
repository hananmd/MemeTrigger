"""Meme Trigger — Qt app entry point.

Loads + validates config, starts the camera worker thread, shows a live
preview window, and runs raw detections through the gesture manager's
debounce state machine. Overlay wiring arrives in Session 5.
"""

from __future__ import annotations

import logging
import sys

import cv2
import numpy as np
from PyQt6.QtGui import QImage, QPixmap
from PyQt6.QtWidgets import QApplication, QLabel

from camera import FRAME_HEIGHT, FRAME_WIDTH, CameraWorker
from config import load_config
from gesture_manager import GestureManager

logger = logging.getLogger(__name__)


class PreviewWindow(QLabel):
    """Live camera preview; receives frames from the worker via a signal."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Meme Trigger — Preview")
        self.setFixedSize(FRAME_WIDTH, FRAME_HEIGHT)
        self.setText("Waiting for camera...")

    def show_frame(self, frame: np.ndarray) -> None:
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        height, width, _ = rgb.shape
        image = QImage(rgb.data, width, height, 3 * width, QImage.Format.Format_RGB888)
        self.setPixmap(QPixmap.fromImage(image))


def main() -> int:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    load_config()

    app = QApplication(sys.argv)
    preview = PreviewWindow()
    worker = CameraWorker()
    gesture_manager = GestureManager()
    worker.frame_ready.connect(preview.show_frame)
    worker.detections.connect(gesture_manager.process)
    worker.error.connect(lambda message: logger.error("%s", message))
    app.aboutToQuit.connect(worker.stop)

    preview.show()
    worker.start()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
