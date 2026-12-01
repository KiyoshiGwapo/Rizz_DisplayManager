"""Open the operating system's own Cast and Sound settings. Each returns False on any failure."""
from __future__ import annotations

import logging
import os
import shutil
import subprocess
import sys

log = logging.getLogger(__name__)

_LINUX_SOUND = (["gnome-control-center", "sound"], ["systemsettings", "kcm_pulseaudio"], ["pavucontrol"])


def _startfile(uri: str) -> bool:
    try:
        os.startfile(uri)  # type: ignore[attr-defined]
        return True
    except Exception as exc:  # OSError and friends
        log.info("Could not open %s: %s", uri, exc)
        return False


def _spawn_first(candidates) -> bool:
    for cmd in candidates:
        if shutil.which(cmd[0]):
            try:
                subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL, start_new_session=True)
                return True
            except Exception as exc:
                log.info("Could not start %s: %s", cmd[0], exc)
                return False
    return False


def open_cast_settings() -> bool:
    if sys.platform == "win32":
        return (_startfile("ms-settings-connectabledevices:devicediscovery")
                or _startfile("ms-settings:display"))
    if sys.platform.startswith("linux"):
        return _spawn_first([["gnome-network-displays"]])
    return False


def open_sound_settings() -> bool:
    if sys.platform == "win32":
        return _startfile("ms-settings:sound")
    if sys.platform.startswith("linux"):
        return _spawn_first(_LINUX_SOUND)
    return False
