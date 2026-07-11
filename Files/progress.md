# progress.md — Meme Trigger

> Claude Code: update this at the END of every session. Keep entries short and factual.

## Current status
- **Phase:** Session 5 complete
- **Next step:** Session 6 — Polish + README + Ship: logging pass, graceful shutdown, edge cases (no webcam, empty config, all memes missing), README (install/add memes/run/architecture/Windows caveat), final manual test pass, tag v0.1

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

### Session 2 — Hand Detection (2026-07-11)
**Done:**
- `hand_detector.py`: `HandDetector` wraps MediaPipe Hands (legacy API, one hand, `model_complexity=0`). Converts 21 landmarks to pixel coords; pure-geometry heuristics classify one gesture/frame and return `list[(event, confidence)]` (confidence = handedness score)
- Heuristics: non-thumb finger extended when tip is farther from wrist than its PIP; thumb extended when tip farther from wrist than thumb MCP; OK_SIGN pinch = thumb-index tip gap < 0.35 × hand scale (wrist→middle MCP), so it's scale-independent
- Priority classifier: OK_SIGN → OPEN_PALM → PEACE → THUMBS_UP (OK's pinch curls the index, so no collision with PEACE/OPEN_PALM)
- `camera.py`: creates the detector inside `run()` (MediaPipe is single-thread), added `detections = pyqtSignal(list)`, emits detections per frame, closes detector in `finally`
- Console logging via `_log_detections`: logs only on gesture change (legibility), NOT the debounce state machine — that's Session 4

**Works / verified:**
- Classifier smoke-tested against synthetic poses for all four gestures + fist(None) — all correct
- Full pipeline imports; `HandDetector.detect()` on a blank frame returns `[]`; `CameraWorker.detections` signal present
- NOT yet verified: live webcam gesture recognition (requires user in front of the camera). Run `python main.py`, perform each gesture, confirm it logs

**Known issues:**
- Heuristic thresholds (`OK_PINCH_RATIO`, finger-extension margins) are untuned against a real hand; may need adjustment after live testing
- Gesture logs on every change with no stability debounce yet (flicker can double-log) — resolved in Session 4

**Decisions made:**
- Confidence = MediaPipe handedness classification score (honest, model-provided; no separate heuristic confidence)
- `model_complexity=0` (lite hand model) to protect FPS; revisit if accuracy is poor
- Landmark math kept local to `hand_detector.py` per the architecture rule (detectors own their heuristics; `utils` untouched)

**Next step:**
- Session 3 — `face_detector.py`: MediaPipe Face Mesh, SMILE + SURPRISE heuristics, same `(event, confidence)` interface, wire alongside hands; watch FPS

### Session 3 — Face Expressions (2026-07-11)
**Done:**
- `face_detector.py`: `FaceDetector` wraps MediaPipe Face Mesh (legacy API, one face, `refine_landmarks=False`). Converts 468 landmarks to pixel coords; pure-geometry heuristics classify one expression/frame and return `list[(event, confidence)]`
- All measurements normalized by inter-ocular distance (outer eye corners 33↔263) so thresholds are scale/distance-independent
- SMILE: mouth corners (61, 291) lift above the lip-centre line (mid of inner lips 13/14). SURPRISE: inner-lip vertical gap large AND eyebrows (105/334) raised far from upper eyelids (159/386) — two-signal test so a laughing open-mouth smile isn't read as surprise
- Priority classifier: SURPRISE (two-signal, more specific) → SMILE. NEUTRAL never emitted
- `camera.py`: creates `FaceDetector` in `run()` alongside hands; combined `detections = hands + face` (hands first so they win priority in Session 4); closes face detector in `finally`; legibility logger message made event-agnostic ("detected: …")

**Works / verified:**
- Classifier smoke-tested against synthetic poses: neutral→None, smile→SMILE, surprise→SURPRISE, and open-mouth-smile-without-brow-raise→SMILE (not SURPRISE) — all correct
- Full pipeline imports; Face Mesh loads; `FaceDetector.detect()` on a blank frame returns `[]`
- NOT yet verified: live webcam expression recognition + FPS impact of running both models per frame (requires user at the camera). Run `python main.py`, smile / act surprised, confirm each logs; watch the rolling FPS line

**Known issues:**
- Heuristic thresholds (`SMILE_LIFT_MIN`, `MOUTH_OPEN_MIN`, `BROW_RAISE_MIN`, `_CONF_SPAN`) are untuned against a real face; adjust after live testing
- Both MediaPipe models now run every frame; if measured FPS drops badly, add even/odd frame alternation (spec §Performance) — deferred until FPS demands it, not added speculatively

**Decisions made:**
- Face confidence is heuristic-derived (how far the measurement sits past its threshold, clamped [0,1]) — Face Mesh gives no classification score, unlike Hands' handedness score; documented honestly in the module
- Landmark math kept local to `face_detector.py` per the architecture rule (detectors own their heuristics; `utils` untouched)
- No even/odd frame alternation yet — only add if live FPS demands it

**Next step:**
- Session 4 — `gesture_manager.py`: per-event state machine (N=5 stable frames to fire, edge-triggered once, re-arm after N absent frames), hand > face priority, single `event_triggered(event, confidence)` signal

### Session 4 — Gesture Manager (2026-07-11)
**Done:**
- `gesture_manager.py`: `GestureManager(QObject)` — single-candidate debounce state machine. Treats `detections[0]` as the frame's event (camera worker already orders hands before faces and each detector returns at most one result, so list order alone encodes the full priority rule — no separate priority logic needed here)
- Tracks a stability counter (fires once `stable_count >= N=5`) and an absence counter for the currently-armed event (re-arms, allowing a refire, once `absent_count >= N=5`); emits `event_triggered(event, confidence)` and logs `"TRIGGERED <event> conf=<x>"`
- `main.py`: instantiates `GestureManager`, connects `worker.detections` → `gesture_manager.process`

**Works / verified:**
- Synthetic smoke test (no camera) covering all DoD scenarios: holding an event 8 frames fires exactly once; sub-threshold flicker never fires; brief absence (2 frames, < N) does not re-arm/retrigger; long absence (5 frames, >= N) re-arms and refires on reappearance; simultaneous hand+face detections in one frame → hand wins
- Full pipeline import (`python -c "import main"`) succeeds with the manager wired in
- NOT yet verified: live webcam run — holding a real smile/gesture for ~5 seconds and confirming exactly one `TRIGGERED` log line (requires user at the camera)

**Known issues:**
- None new. Heuristic threshold tuning (from Sessions 2–3) still outstanding, to be done during a live test pass

**Decisions made:**
- Single global candidate/armed-event tracking (not one state machine per event) — sufficient because the camera worker already emits at most one priority-selected event per frame, so only one event can ever be "current" at a time; simpler than per-event tracking with an equivalent result
- Priority is enforced implicitly by consuming `detections[0]`, not by re-deriving hand/face priority inside `gesture_manager` — avoids duplicating logic that already lives in `camera.py`'s emit order

**Next step:**
- Session 5 — `overlay.py`: frameless always-on-top translucent overlay, PNG/JPG via QPixmap and GIF via QMovie, fade in → hold 2s → fade out, new event before timeout replaces cleanly; wire `gesture_manager.event_triggered` → overlay with meme path looked up from config

### Interim — Real meme mapping + 2 new gestures (2026-07-12, user-directed)
**Done:**
- User added 8 real meme files to `memes/`; `config.json` now maps all of them (content-matched: each meme is triggered by the gesture/expression it depicts where one exists)
- Two new hand gestures added at user request (all 6 original events were taken): `POINT_UP` ☝️ (index extended + pointing up, others curled, not pinched) → "Dei Thambeyy!" meme; `CALL_ME` 🤙 (thumb + pinky extended, index/middle/ring curled) → `frd.jpg`
- `events.py`: POINT_UP, CALL_ME constants added to HAND_EVENTS; `hand_detector.py`: `_index_points_up()` helper + two classifier branches (distinct extended-finger sets — no collision with existing four)
- Renamed the Kamal Haasan meme file: original name contained emoji, which raises `UnicodeEncodeError` when printed/logged to the cp1252 Windows console

**Works / verified:**
- Synthetic-pose smoke test: POINT_UP, CALL_ME, all four original gestures (regression), fist→None, and index-pointing-DOWN→None (direction guard) — all pass
- `load_config()` returns 8/8 valid mappings; `import main` succeeds
- NOT yet verified: live webcam test of any gesture (still outstanding from Sessions 2–5)

**Done (continued — SURPRISE fix):**
- Live testing revealed SURPRISE never fires: `BROW_RAISE_MIN = 0.42` was anthropometrically unreachable (brow→eyelid gap normalized by inter-ocular distance is ~0.17-0.20 neutral, ~0.28-0.33 fully raised; wide shocked eyes lift the eyelid toward the brow, shrinking the gap further)
- Retuned: `BROW_RAISE_MIN` 0.42 → 0.25, `MOUTH_OPEN_MIN` 0.30 → 0.25 (`face_detector.py`)
- Added throttled (1/s) DEBUG log of raw face measurements (`corner_lift`/`mouth_open`/`brow_raise` vs. thresholds) and a `--debug` flag in `main.py` to enable it — evidence-based tuning against the user's real face instead of guessing
- Synthetic-pose test with realistic geometry: neutral→None, shocked (brow 0.28, mouth 0.30)→SURPRISE, smile→SMILE, laughing open-mouth smile→SMILE not SURPRISE, talking (open mouth, neutral brows)→None — all pass

**Known issues:**
- New heuristic thresholds untuned against a real hand, same as the original four
- Retuned face thresholds are anthropometric estimates; confirm with `python main.py --debug` measurement logs on a real face

**Decisions made:**
- Meme filenames must be console-safe (no emoji) — Windows console is cp1252; logging a path with emoji raises UnicodeEncodeError
- Face thresholds must sit inside the anthropometrically reachable band; verify with `--debug` measurement logs, not guesses

**Next step:**
- Session 6 unchanged — Polish + README + Ship; live test pass now covers 8 events

### Session 5 — Overlay Window (2026-07-12)
**Done:**
- `overlay.py`: `MemeOverlay(QWidget)` — frameless, always-on-top (`FramelessWindowHint | WindowStaysOnTopHint | Tool`), `WA_TranslucentBackground`, `WA_ShowWithoutActivating` (never steals focus). A single child `QLabel` holds the media
- Stills (PNG/JPG) load via `QPixmap`; GIFs via `QMovie` (dispatched on `.gif` suffix). Both guard invalid/unreadable files (warn, show nothing). GIF frame size read via `jumpToFrame(0)` + `currentPixmap().size()`; window/label sized to the media and centered on the active screen
- Fade in → hold 2s → fade out via ONE reusable `QPropertyAnimation` on a `QGraphicsOpacityEffect` (on the label) + one single-shot hold `QTimer`. Sequence: fade-in finishes → start hold timer; hold fires → fade-out; fade-out finishes → hide + stop movie (`_fading_out` flag distinguishes the two fade directions on the shared animation's `finished`)
- `show_meme(path)` calls `_reset()` first (stop animation, stop hold timer, stop+drop movie, clear label, opacity→0) so a new event mid-sequence replaces cleanly with no ghost windows or overlapping animations
- `main.py`: keeps the `load_config()` dict, instantiates `MemeOverlay`, connects `gesture_manager.event_triggered` → `show_meme_for(event, conf)` which looks up the meme path from config (logs + ignores unmapped events), and shows the overlay

**Works / verified:**
- `import main` / `import overlay` succeed with everything wired
- Offscreen behavioral test (`QT_QPA_PLATFORM=offscreen`) driving real PNGs: fade-in ramps opacity 0→1, holds at 1.0, fades to 0 and hides — full lifecycle confirmed. Replacing the meme mid-fade resets opacity to 0 and restarts on the new image within the SAME single window (no ghost window, no animation overlap)
- NOT yet verified: live webcam → gesture → real meme popup (requires user at camera AND meme files present). GIF (`QMovie`) path not exercised with a real animated GIF yet

**Known issues:**
- `memes/` still holds only `.gitkeep`, so config currently resolves to 0 valid mappings — every trigger logs "no meme mapped" until the user drops real files matching `config.json`. Expected at this stage
- Overlay always centers on screen; no per-meme positioning (out of scope for MVP)

**Decisions made:** (added to Decisions log table above)
- Opacity effect applied to the inner `QLabel`, not the top-level widget — avoids the known `QGraphicsOpacityEffect` + `WA_TranslucentBackground` conflict on a translucent top-level window
- One shared fade animation with a `_fading_out` flag rather than two animation objects — simpler; the flag routes `finished` to either "start hold" or "hide"
- `Qt.WindowType.Tool` + `WA_ShowWithoutActivating` so the overlay stays off the taskbar and never steals focus from the user's foreground app

**Next step:**
- Session 6 — Polish + README + Ship (see Current status / roadmap §Session 6)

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
