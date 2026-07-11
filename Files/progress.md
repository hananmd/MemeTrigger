# progress.md — Meme Trigger

> Claude Code: update this at the END of every session. Keep entries short and factual.

## Current status
- **Phase:** Session 1 complete
- **Next step:** Session 2 — hand detection (MediaPipe Hands, gesture heuristics)

## Decisions log
| # | Decision | Why |
|---|----------|-----|
| 1 | Face Mesh only, no separate Face Detection module | Mesh already localizes face; avoids redundant compute |
| 2 | Legacy `mp.solutions` API, mediapipe==0.10.x, Python 3.10–3.12 | Simplest for MVP; Tasks API migration deferred |
| 3 | Camera/detection in QThread, UI via pyqtSignal | PyQt6 main thread must stay free or UI freezes |
| 4 | Debounce: N=5 stable frames to fire, N=5 absent frames to re-arm | MediaPipe flickers frame-to-frame |
| 5 | Priority: hand gestures > face expressions | Hands are deliberate; faces are ambient |
| 6 | NEUTRAL is internal reset state, never a trigger | Prevents accidental meme mapping |
| 7 | Windows-first; no cross-platform transparency promises | Wayland transparency/click-through is flaky |
| 8 | mediapipe pinned to ==0.10.21 (not just 0.10.x) | 0.10.26+ removed the legacy `mp.solutions` API entirely (0.10.35 ships Tasks only) |
| 9 | numpy<2 + opencv 4.10.0.84 pinned | mediapipe 0.10.21 requires numpy<2; opencv 5.x requires numpy>=2 — 4.10 is the compatible build |

## Session log

### Session 0 — Planning (done)
- Spec reviewed and refined (see spec.md)
- Doc set created: CLAUDE.md, roadmap.md, progress.md, spec.md
- Known issues: none
- Next: Session 1

### Session 1 — Skeleton + Camera + Config (2026-07-11)
**Done:**
- Full project structure created at repo root: `main.py`, `camera.py`, `config.py`, `events.py`, `utils.py`, stubs with docstrings for `face_detector.py`, `hand_detector.py`, `gesture_manager.py`, `overlay.py`, plus `config.json`, `requirements.txt`, `.gitignore`, `README.md` (stub), `memes/`
- `events.py`: all event constants, NEUTRAL internal-only, FACE/HAND/TRIGGERABLE groupings
- `config.py`: `load_config()` — warns and skips NEUTRAL, unknown keys, non-string paths, missing meme files; never crashes
- `camera.py`: `CameraWorker(QThread)` — capture, 640x480 downscale, `frame_ready`/`error` signals, rolling FPS logged 1/s
- `utils.py`: `FPSCounter` (rolling window of 30 timestamps)
- `main.py`: Qt app with live `PreviewWindow` (QLabel), graceful worker stop on quit
- venv created (Python 3.12.10), all deps installed

**Works / verified:**
- `python main.py` opens live preview; rolling FPS ~27–33 logged to console
- Config validation warns per missing meme file and runs with 0 mappings without crashing

**Known issues:**
- `memes/` is empty — all sample config mappings are skipped until user adds files (expected at this stage)

**Decisions made:** (added to Decisions log above)
- mediapipe pinned to ==0.10.21 — 0.10.26+ removed the legacy `mp.solutions` API
- numpy<2 + opencv-python/opencv-contrib-python 4.10.0.84 pinned for compatibility with mediapipe 0.10.21

**Next step:**
- Session 2 — `hand_detector.py`: MediaPipe Hands, heuristics for THUMBS_UP / PEACE / OPEN_PALM / OK_SIGN, wire into camera worker, console-log detections

<!-- Template for each session:

### Session N — <title> (<date>)
**Done:**
- ...

**Works / verified:**
- ...

**Known issues:**
- ...

**Decisions made:** (also add to Decisions log table above)
- ...

**Next step:**
- ...
-->
