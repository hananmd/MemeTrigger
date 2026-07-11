# roadmap.md — Meme Trigger build plan

Each session is sized to fit one Claude Code context window comfortably.
Rule: finish the session's Definition of Done (DoD) before moving on. If a session
runs long, stop, update progress.md, and continue in the next session.

---

## Session 1 — Skeleton + Camera + Config
**Scope**
- Create project structure (all files as empty stubs with docstrings), requirements.txt, .gitignore
- `events.py`: event constants + NEUTRAL internal state
- `config.py`: load + validate config.json (missing files → warn & skip; unknown keys → warn)
- `camera.py`: OpenCV capture wrapped in a QThread worker emitting frames via pyqtSignal
- `main.py`: minimal Qt app showing live preview window from the worker thread
- `utils.py`: rolling FPS counter

**DoD:** `python main.py` opens a live preview at usable FPS, console prints FPS, config loads with validation warnings working. Commit.

---

## Session 2 — Hand Detection
**Scope**
- `hand_detector.py`: MediaPipe Hands (legacy API), one hand, 640x480 input
- Heuristics for THUMBS_UP, PEACE, OPEN_PALM, OK_SIGN (finger-extension logic from landmarks; OK = thumb-index tip distance small + other three fingers extended)
- Returns list of (event, confidence) per frame
- Wire into camera worker; console logs detections live

**DoD:** All four gestures print to console reliably when performed, with confidence. No overlay yet. Commit.

---

## Session 3 — Face Expressions
**Scope**
- `face_detector.py`: MediaPipe Face Mesh (legacy API), one face
- Heuristics: SMILE (mouth aspect ratio / corner lift), SURPRISE (mouth open + eyebrow raise), else NEUTRAL
- Same (event, confidence) interface as hand detector
- Wire into camera worker alongside hands; check FPS — if it drops badly, add even/odd frame alternation

**DoD:** Smile and surprise print to console reliably; neutral face prints nothing. FPS acceptable. Commit.

---

## Session 4 — Gesture Manager (state machine)
**Scope**
- `gesture_manager.py`: per-event state machine
  - Fire only after N consecutive stable frames (default 5)
  - Edge-triggered: fire once, re-arm only after N absent frames
  - Priority: hands > face; first detected wins within category
- Emits a single `event_triggered(event, confidence)` signal
- Console logs: "TRIGGERED <event> conf=<x>"

**DoD:** Holding a smile for 5 seconds triggers exactly once. Flickery detections don't retrigger. Simultaneous smile + thumbs up → thumbs up wins. Commit.

---

## Session 5 — Overlay Window
**Scope**
- `overlay.py`: frameless, always-on-top, translucent QWidget
- Displays PNG/JPG via QPixmap, GIF via QMovie
- Fade in (QPropertyAnimation on QGraphicsOpacityEffect) → hold 2s → fade out
- New event before timeout → replace immediately (cancel running animation cleanly)
- Connect gesture_manager signal → overlay; look up meme path from config

**DoD:** Each mapped gesture pops its meme with fade in/out; rapid gesture switching replaces cleanly with no ghost windows or animation glitches. Commit.

---

## Session 6 — Polish + README + Ship
**Scope**
- Console logging pass: event, confidence, meme path, FPS in clean format
- Graceful shutdown (camera release, thread quit)
- Edge cases: webcam missing, empty config, all memes missing
- Sample memes folder note (user adds own files)
- README.md: installation, requirements, adding memes, editing config.json, running, architecture diagram (text), Windows-first caveat
- Final manual test pass of every event

**DoD:** Fresh clone → pip install → add memes → runs. README complete. Tag v0.1. Write blog post / LinkedIn video after this.

---

## Future (do not build — reference only)
AI emotion classification, DeepFace, custom gesture recording, voice triggers, hotkeys, multi-monitor, streaming/OBS mode, animated transitions, themes.
