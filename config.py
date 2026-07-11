"""Load and validate config.json (EVENT -> meme file path).

Validation never crashes the app: unreadable or malformed JSON yields an empty
mapping; NEUTRAL, unknown event keys, and mappings whose meme file is missing
are warned about and skipped. The app runs with whatever is valid.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

from events import NEUTRAL, TRIGGERABLE_EVENTS

logger = logging.getLogger(__name__)

DEFAULT_CONFIG_PATH = Path("config.json")


def load_config(path: Path = DEFAULT_CONFIG_PATH) -> dict[str, str]:
    """Return a validated EVENT -> meme path mapping; invalid entries are skipped."""
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        logger.warning("Config file %s not found; running with no mappings.", path)
        return {}
    except (json.JSONDecodeError, OSError) as exc:
        logger.warning("Could not read config %s (%s); running with no mappings.", path, exc)
        return {}

    if not isinstance(raw, dict):
        logger.warning("Config root must be a JSON object; running with no mappings.")
        return {}

    valid: dict[str, str] = {}
    for event, meme_path in raw.items():
        if event == NEUTRAL:
            logger.warning("NEUTRAL cannot be mapped to a meme; skipping.")
            continue
        if event not in TRIGGERABLE_EVENTS:
            logger.warning("Unknown event key %r in config; skipping.", event)
            continue
        if not isinstance(meme_path, str):
            logger.warning("Meme path for %s must be a string; skipping.", event)
            continue
        if not Path(meme_path).is_file():
            logger.warning("Meme file %r for %s not found; skipping.", meme_path, event)
            continue
        valid[event] = meme_path

    logger.info(
        "Config loaded: %d valid mapping(s)%s",
        len(valid),
        f" ({', '.join(valid)})" if valid else "",
    )
    return valid
