"""App-level preferences: the things that outlive a single download.

Kept apart from `core.Options`, which is per-job. These live next to the saved
queue and are read at launch, so the app comes back the way it was left.
"""

from __future__ import annotations

import json
import os
import tempfile
from typing import Any

from .core import DEFAULT_DIR, PRESETS
from .state import STATE_DIR

SETTINGS_FILE = os.path.join(STATE_DIR, "settings.json")

THEMES = ("auto", "light", "dark")

DEFAULTS: dict[str, Any] = {
    "theme": "auto",             # auto follows the OS
    "out_dir": "",               # "" means core.DEFAULT_DIR
    "quality": "best",           # the preset the picker starts on
    "notify": True,
    "watch_clipboard": False,
    "workers": 3,                # concurrent downloads
    "resume_on_launch": True,
}


def clean(raw: dict[str, Any], base: dict[str, Any] | None = None) -> dict[str, Any]:
    """Coerce whatever is on disk (or came from the UI) into something usable.

    Anything unrecognised is dropped rather than trusted: this file is small,
    hand-editable, and read at launch, so a bad value must not stop the app.

    `base` is what an unusable value falls back to — pass the settings currently
    in force so a bad edit keeps them, rather than silently resetting to the
    built-in defaults.
    """
    s = dict(base or DEFAULTS)
    for k, v in DEFAULTS.items():
        s.setdefault(k, v)
    if not isinstance(raw, dict):
        return s

    if raw.get("theme") in THEMES:
        s["theme"] = raw["theme"]
    if isinstance(raw.get("out_dir"), str):
        s["out_dir"] = raw["out_dir"].strip()
    if raw.get("quality") in PRESETS:
        s["quality"] = raw["quality"]
    for flag in ("notify", "watch_clipboard", "resume_on_launch"):
        if flag in raw:
            s[flag] = bool(raw[flag])
    try:
        s["workers"] = max(1, min(8, int(raw.get("workers", s["workers"]))))
    except (TypeError, ValueError):
        pass
    return s


def load() -> dict[str, Any]:
    try:
        with open(SETTINGS_FILE) as fh:
            return clean(json.load(fh))
    except (OSError, json.JSONDecodeError):
        return dict(DEFAULTS)


def save(values: dict[str, Any]) -> dict[str, Any]:
    """Write settings atomically. Returns what was actually stored."""
    stored = clean(values)
    try:
        os.makedirs(os.path.dirname(SETTINGS_FILE), exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(SETTINGS_FILE), suffix=".tmp")
        with os.fdopen(fd, "w") as fh:
            json.dump(stored, fh, indent=2)
        os.replace(tmp, SETTINGS_FILE)
    except OSError:
        # Losing a preference beats refusing to change it in the running app.
        pass
    return stored


def out_dir(values: dict[str, Any]) -> str:
    """The download folder these settings ask for, expanded."""
    return os.path.expanduser(values.get("out_dir") or DEFAULT_DIR)
