"""The player's own corrections to our idea of NYT's answer list.

Saved next to the app so they last between sessions. On a shared, hosted copy
app.py skips the saving, so one visitor's corrections never reach another's.
"""

import json
import os

CORRECTIONS_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "my_corrections.json")


def _clean(words):
    if not isinstance(words, list):
        return []
    good = (w for w in words if isinstance(w, str) and w.isascii() and w.isalpha() and len(w) >= 4)
    return list(dict.fromkeys(w.lower() for w in good))


def loadCorrections(path=CORRECTIONS_PATH):
    """Returns (rejected, accepted). A missing or damaged file is just no corrections."""
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        return _clean(data.get("rejected")), _clean(data.get("accepted"))
    except (OSError, ValueError, AttributeError):
        return [], []


def saveCorrections(rejected, accepted, path=CORRECTIONS_PATH):
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"rejected": rejected, "accepted": accepted}, f, indent=2)
    except OSError:
        pass  # a read-only folder should not stop the game
