# spec.md — Meme Trigger (refined spec, v1.1)

This supersedes the original brief. Changes from v1.0 are marked [CHANGED] / [ADDED].

## Goal
When the webcam detects a mapped facial expression or hand gesture, instantly show the
user-assigned meme (PNG/JPG/GIF) in a floating overlay: fade in → hold 2s → fade out.
Manual mappings only, via config.json. MVP — prioritize reliability over perfection.

## Tech stack
- Python 3.10–3.12 [CHANGED: 3.13 excluded — MediaPipe unsupported]
- mediapipe==0.10.x, legacy `mp.solutions` API [ADDED: pinned]
- Face Mesh + Hands only [CHANGED: separate Face Detection module removed — Mesh localizes the face itself]
- OpenCV, PyQt6, NumPy, JSON config

## Events (constants, single source of truth)
Face: SMILE, SURPRISE
Hands: THUMBS_UP, PEACE, OPEN_PALM, OK_SIGN
Internal: NEUTRAL — reset state only, never triggerable, never mappable [CHANGED]

## Detection heuristics (simple, imperfect is fine)
- SMILE: mouth aspect ratio / mouth-corner lift from Face Mesh landmarks
- SURPRISE: mouth open + eyebrow raise
- THUMBS_UP / PEACE / OPEN_PALM: finger extension states from hand landmarks
- OK_SIGN: thumb-index fingertip distance below threshold AND middle/ring/pinky extended [ADDED: avoids pinch collision]
- Input frames downscaled to 640x480 before inference [ADDED]

## Threading model [ADDED — required, not optional]
- Camera capture + detection runs in a QThread worker
- Worker emits frames (for preview) and detections via pyqtSignal
- Overlay + preview live on the Qt main thread; worker never touches UI

## Gesture manager state machine [CHANGED — replaces simple cooldown]
Per event:
- FIRE only after N consecutive frames of stable detection (default N=5) — debounces MediaPipe flicker
- Edge-triggered: fire ONCE per appearance
- RE-ARM only after N consecutive frames of absence
- Priority when multiple events in one frame: hand > face; within category, first detected wins [ADDED]

## Config
config.json maps EVENT → meme path. On startup:
- Warn and skip mappings whose file doesn't exist [ADDED]
- Warn on unknown event keys [ADDED]
- Never crash on bad config; run with whatever is valid

Example:
```json
{
  "SMILE": "memes/smile.gif",
  "SURPRISE": "memes/pikachu.png",
  "THUMBS_UP": "memes/thumbsup.gif",
  "PEACE": "memes/chill.png",
  "OPEN_PALM": "memes/hello.gif",
  "OK_SIGN": "memes/perfect.png"
}
```

## Overlay
- Frameless, always-on-top, translucent background (WA_TranslucentBackground + FramelessWindowHint)
- PNG/JPG via QPixmap; GIF via QMovie
- Fade in → visible 2s → fade out (QGraphicsOpacityEffect + QPropertyAnimation)
- New event before timeout → replace current meme immediately, cancel running animation cleanly
- Windows-first. Linux/Wayland transparency not guaranteed [ADDED]

## Performance
- Target 30 FPS preview; detection at ~15 Hz per model is acceptable
- If FPS poor after downscaling: alternate face inference (even frames) / hand inference (odd frames) [ADDED — only if measured FPS demands]

## Logging (console)
Event name, confidence, triggered meme path, rolling-average FPS

## Project structure
```
meme-trigger/
  main.py            # Qt app entry, wiring
  camera.py          # QThread capture worker
  face_detector.py   # Face Mesh + expression heuristics
  hand_detector.py   # Hands + gesture heuristics
  gesture_manager.py # state machine, priority, event signal
  overlay.py         # meme overlay window
  events.py          # event constants [ADDED]
  config.py          # config load + validation
  utils.py           # FPS counter, landmark math helpers
  config.json
  memes/
  README.md
  requirements.txt
```

## Out of scope (future only)
AI emotion classification, DeepFace, custom gesture recording, voice triggers,
hotkeys, multi-monitor overlay, streaming mode, OBS integration, animated
transitions, custom themes.
