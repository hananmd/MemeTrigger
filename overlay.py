"""Meme overlay window: frameless, always-on-top, translucent QWidget.

Shows PNG/JPG via QPixmap and GIF via QMovie with fade in -> hold 2s -> fade
out (QGraphicsOpacityEffect + QPropertyAnimation). A new event before timeout
replaces the current meme immediately, cancelling the running animation.

Stub — implemented in Session 5.
"""
