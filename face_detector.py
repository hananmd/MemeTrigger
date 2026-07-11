"""Face expression detection via MediaPipe Face Mesh (legacy mp.solutions API).

Heuristics for SMILE (mouth aspect ratio / corner lift) and SURPRISE
(mouth open + eyebrow raise); anything else is NEUTRAL. Returns a list of
(event, confidence) tuples per frame.

Stub — implemented in Session 3.
"""
