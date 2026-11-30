"""Cursor position and clip helpers (GetCursorPos / SetCursorPos / ClipCursor).

Remote View capture mode moves the real cursor onto the target monitor and clips it there.
Nothing in this module injects mouse input.
"""
from __future__ import annotations

import ctypes
import logging
from ctypes import wintypes as wt

from . import native as n

log = logging.getLogger(__name__)


def get_cursor_pos() -> tuple[int, int]:
    pt = n._POINT()
    if not n.user32.GetCursorPos(ctypes.byref(pt)):
        raise ctypes.WinError(ctypes.get_last_error())
    return pt.x, pt.y


def set_cursor_pos(x: int, y: int) -> None:
    if not n.user32.SetCursorPos(int(x), int(y)):
        raise ctypes.WinError(ctypes.get_last_error())


def clip_cursor(x: int, y: int, w: int, h: int) -> None:
    """Confine the cursor to the rectangle (x, y, w, h) in physical pixels."""
    rect = wt.RECT(int(x), int(y), int(x) + int(w), int(y) + int(h))
    if not n.user32.ClipCursor(ctypes.byref(rect)):
        raise ctypes.WinError(ctypes.get_last_error())


def unclip_cursor() -> None:
    """Remove any cursor confinement. Never raises."""
    try:
        if not n.user32.ClipCursor(None):
            log.warning("ClipCursor(NULL) failed: %s", ctypes.WinError(ctypes.get_last_error()))
    except Exception:
        log.exception("Could not release the cursor clip")
