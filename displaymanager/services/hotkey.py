"""Global hotkey, re-exported from the platform module."""
from __future__ import annotations

import sys

if sys.platform == "win32":
    from .windows.hotkey import GlobalHotkey
else:
    from .linux.hotkey import GlobalHotkey

__all__ = ["GlobalHotkey"]
