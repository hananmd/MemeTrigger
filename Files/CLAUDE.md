# CLAUDE.md — Meme Trigger

## What this project is
A desktop app (Windows) that watches the webcam and, when it detects a mapped facial expression or hand gesture, shows the user-assigned meme (PNG/JPG/GIF) in a borderless always-on-top overlay with fade in/out.

This is an MVP. It is NOT an AI meme recommender. Mappings are manual via `config.json`.

## Session protocol (IMPORTANT)
1. At the start of EVERY session, read `spec.md`, `roadmap.md`, and `progress.md` before writing any code.
2. Work ONLY on the current session's scope as defined in `roadmap.md`. Do not build ahead.
3. At the end of the session, update `progress.md`: what was done, what works, known issues, exact next step.
4. If a design decision is made or changed mid-session, record it in `progress.md` under "Decisions".

## Tech stack (pinned — do not change without asking)
- Python 3.10–3.12 (MediaPipe does not support 3.13)
- mediapipe==0.10.x using the LEGACY `mp.solutions` API (Face Mesh + Hands only — no separate Face Detection module)
- opencv-python
- PyQt6
- numpy
- JSON config, no database

## Architecture rules
- Camera + detection pipeline runs in a `QThread` worker. It NEVER touches the UI directly. It emits events via `pyqtSignal`. The overlay and any preview window live on the Qt main thread.
- Event names are constants defined in ONE place (`events.py` or `config.py`): SMILE, SURPRISE, THUMBS_UP, PEACE, OPEN_PALM, OK_SIGN. NEUTRAL is an internal reset state, never a triggerable event.
- `gesture_manager.py` owns the per-event state machine: an event fires only after N consecutive stable frames (default 5), fires ONCE (edge-triggered), and re-arms only after N consecutive absent frames.
- Priority when multiple events fire in one frame: hand gestures beat face expressions; within a category, first detected wins.
- Config loader validates on startup: warn and skip mappings whose meme file is missing; warn on unknown event keys. Never crash on bad config.
- Detection heuristics live in their detector files. `gesture_manager` only consumes boolean/confidence detections — it knows nothing about landmarks.

## Coding style
- Type hints everywhere. Short functions. No globals.
- OOP where it earns its place; no speculative abstractions. This is an MVP.
- Downscale frames to 640x480 before inference. If FPS is poor, alternate face/hand inference on even/odd frames — but only add this if measured FPS demands it.
- Log to console: event, confidence, triggered meme path, FPS (rolling average).

## Working style for the user (Hanan)
- Build incrementally, step by step, per the roadmap session scope. Do not generate whole subsystems ahead of the current step.
- Before writing a non-trivial module, give a 3–5 line mental model of how it works, then implement.
- Flag any flaw or risk you notice instead of silently working around it.

## What NOT to do
- No Tasks API migration, no DeepFace, no voice/hotkeys/OBS — those are in "Future" in spec.md only.
- No cross-platform promises in README (Windows-first; note Linux/Wayland transparency caveats).
- Do not map NEUTRAL to a meme.
