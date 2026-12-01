"""Cursor helpers for Remote View control mode. Delegates lazily to the platform module."""
from __future__ import annotations

import sys


def _impl():
    if sys.platform == "win32":
        from .windows import input as impl
    else:
        from .linux import input as impl
    return impl


def get_cursor_pos() -> tuple[int, int]:
    return _impl().get_cursor_pos()


def set_cursor_pos(x: int, y: int) -> None:
    _impl().set_cursor_pos(x, y)


def clip_cursor(x: int, y: int, w: int, h: int) -> None:
    _impl().clip_cursor(x, y, w, h)


def unclip_cursor() -> None:
    _impl().unclip_cursor()
