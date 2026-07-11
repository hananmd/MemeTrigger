"""Meme overlay window: frameless, always-on-top, translucent QWidget.

Shows PNG/JPG via QPixmap and GIF via QMovie with fade in -> hold 2s -> fade
out (QGraphicsOpacityEffect + QPropertyAnimation). A new event before timeout
replaces the current meme immediately, cancelling the running animation.

Mental model: one QLabel holds the media; one reusable opacity animation plus a
single-shot hold timer drive the fade in -> hold -> fade out sequence. Every
`show_meme` call first resets that machinery (stop animation, stop timer, stop
movie), so a rapid gesture switch swaps media cleanly with no ghost windows or
overlapping animations. Lives on the Qt main thread; driven only by signals.
"""

from __future__ import annotations

import logging
from pathlib import Path

from PyQt6.QtCore import QPropertyAnimation, Qt, QTimer
from PyQt6.QtGui import QMovie, QPixmap
from PyQt6.QtWidgets import (
    QApplication,
    QGraphicsOpacityEffect,
    QLabel,
    QWidget,
)

logger = logging.getLogger(__name__)

HOLD_MS = 2000
FADE_MS = 400


class MemeOverlay(QWidget):
    """Frameless translucent popup that fades a meme in, holds, and fades out."""

    def __init__(self, hold_ms: int = HOLD_MS, fade_ms: int = FADE_MS) -> None:
        super().__init__()
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool  # keep it off the taskbar
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        # Pop up without stealing keyboard focus from whatever the user is doing.
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)

        self._label = QLabel(self)
        self._label.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self._label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._effect = QGraphicsOpacityEffect(self._label)
        self._effect.setOpacity(0.0)
        self._label.setGraphicsEffect(self._effect)

        self._fade = QPropertyAnimation(self._effect, b"opacity", self)
        self._fade.setDuration(fade_ms)
        self._fade.finished.connect(self._on_fade_finished)

        self._hold = QTimer(self)
        self._hold.setSingleShot(True)
        self._hold.setInterval(hold_ms)
        self._hold.timeout.connect(self._start_fade_out)

        self._movie: QMovie | None = None
        self._fading_out = False

    def show_meme(self, path: str) -> None:
        """Display the meme at `path`, replacing any currently showing meme."""
        self._reset()

        if Path(path).suffix.lower() == ".gif":
            if not self._load_gif(path):
                return
        else:
            if not self._load_still(path):
                return

        self.resize(self._label.size())
        self._center_on_screen()
        self._start_fade_in()

    def _load_gif(self, path: str) -> bool:
        movie = QMovie(path)
        if not movie.isValid():
            logger.warning("Could not load GIF %r; nothing shown.", path)
            return False
        movie.jumpToFrame(0)
        size = movie.currentPixmap().size()
        if size.isEmpty():
            logger.warning("GIF %r has no readable frame; nothing shown.", path)
            return False
        self._movie = movie
        self._label.setMovie(movie)
        self._label.resize(size)
        movie.start()
        return True

    def _load_still(self, path: str) -> bool:
        pixmap = QPixmap(path)
        if pixmap.isNull():
            logger.warning("Could not load image %r; nothing shown.", path)
            return False
        self._label.setPixmap(pixmap)
        self._label.resize(pixmap.size())
        return True

    def _start_fade_in(self) -> None:
        self._fading_out = False
        self._fade.stop()
        self._fade.setStartValue(0.0)
        self._fade.setEndValue(1.0)
        self.show()
        self.raise_()
        self._fade.start()

    def _start_fade_out(self) -> None:
        self._fading_out = True
        self._fade.stop()
        self._fade.setStartValue(self._effect.opacity())
        self._fade.setEndValue(0.0)
        self._fade.start()

    def _on_fade_finished(self) -> None:
        if self._fading_out:
            self.hide()
            if self._movie is not None:
                self._movie.stop()
        else:
            self._hold.start()

    def _reset(self) -> None:
        """Cancel any in-flight animation, hold timer, and movie before a swap."""
        self._fade.stop()
        self._hold.stop()
        if self._movie is not None:
            self._movie.stop()
            self._movie = None
        self._label.clear()
        self._effect.setOpacity(0.0)
        self._fading_out = False

    def _center_on_screen(self) -> None:
        screen = self.screen() or QApplication.primaryScreen()
        if screen is None:
            return
        geometry = self.frameGeometry()
        geometry.moveCenter(screen.availableGeometry().center())
        self.move(geometry.topLeft())
