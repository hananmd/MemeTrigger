"""Per-event state machine: debounce, edge-trigger, re-arm, and priority.

An event fires only after N consecutive stable frames (default 5), fires once
per appearance, and re-arms only after N consecutive absent frames. Priority:
hand gestures beat face expressions; first detected wins within a category.
Consumes (event, confidence) detections only — knows nothing about landmarks.

Stub — implemented in Session 4.
"""
