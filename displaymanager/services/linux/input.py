"""Cursor helpers for Remote View control mode on X11 (python-xlib).

Same four functions as the Windows module. Xlib is imported lazily; any Xlib or
import failure surfaces as OSError. Nothing here injects mouse buttons or keys.
"""
from __future__ import annotations

import logging

log = logging.getLogger(__name__)

_display = None
_clip: tuple[int, int, int, int] | None = None


def _disp():
    global _display
    if _display is None:
        try:
            from Xlib import display
            _display = display.Display()
        except Exception as exc:
            raise OSError(f"Could not open the X display: {exc}") from exc
    return _display


def _root():
    try:
        return _disp().screen().root
    except OSError:
        raise
    except Exception as exc:
        raise OSError(f"X display error: {exc}") from exc


def get_cursor_pos() -> tuple[int, int]:
    root = _root()
    try:
        p = root.query_pointer()
        return int(p.root_x), int(p.root_y)
    except Exception as exc:
        raise OSError(f"X display error: {exc}") from exc


def set_cursor_pos(x: int, y: int) -> None:
    root = _root()
    try:
        root.warp_pointer(int(x), int(y))
        _disp().sync()
    except OSError:
        raise
    except Exception as exc:
        raise OSError(f"X display error: {exc}") from exc


def clip_cursor(x: int, y: int, w: int, h: int) -> None:
    """Remember the rectangle and pull the pointer inside it if it is outside."""
    global _clip
    x, y, w, h = int(x), int(y), int(w), int(h)
    _clip = (x, y, w, h)
    px, py = get_cursor_pos()
    nx = min(max(px, x), x + w - 1)
    ny = min(max(py, y), y + h - 1)
    if (nx, ny) != (px, py):
        set_cursor_pos(nx, ny)


def unclip_cursor() -> None:
    """Forget the clip rectangle. Never raises."""
    global _clip
    _clip = None
