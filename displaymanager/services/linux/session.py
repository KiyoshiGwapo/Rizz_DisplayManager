"""Detect the Linux display session type from the environment."""
from __future__ import annotations

import shutil
from collections.abc import Callable, Mapping


def detect_session(env: Mapping[str, str],
                   which: Callable[[str], str | None] = shutil.which) -> str:
    if env.get("XDG_SESSION_TYPE") == "wayland" or (
            env.get("WAYLAND_DISPLAY") and not env.get("DISPLAY")):
        return "wayland"
    if env.get("DISPLAY") and which("xrandr"):
        return "x11"
    return "headless"
