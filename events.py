"""Event constants — the single source of truth for detectable events.

Every module refers to these constants; no string literals elsewhere.
NEUTRAL is an internal reset state: never triggerable, never mappable.
"""

# Face expressions
SMILE = "SMILE"
SURPRISE = "SURPRISE"

# Hand gestures
THUMBS_UP = "THUMBS_UP"
PEACE = "PEACE"
OPEN_PALM = "OPEN_PALM"
OK_SIGN = "OK_SIGN"

# Internal reset state — never a triggerable event
NEUTRAL = "NEUTRAL"

FACE_EVENTS: tuple[str, ...] = (SMILE, SURPRISE)
HAND_EVENTS: tuple[str, ...] = (THUMBS_UP, PEACE, OPEN_PALM, OK_SIGN)
TRIGGERABLE_EVENTS: tuple[str, ...] = HAND_EVENTS + FACE_EVENTS
