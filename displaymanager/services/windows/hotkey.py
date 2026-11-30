"""Global release hotkey via RegisterHotKey and a Qt native event filter.

Used by Remote View to leave capture mode. Defaults to Space with no modifiers.
"""
from __future__ import annotations

import ctypes
import logging
from ctypes import wintypes

from PySide6.QtCore import QAbstractNativeEventFilter, QCoreApplication, QObject, Signal

MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_NOREPEAT = 0x4000
VK_SPACE = 0x20
WM_HOTKEY = 0x0312

_user32 = ctypes.WinDLL("user32", use_last_error=True)
_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_user32.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
_user32.RegisterHotKey.restype = wintypes.BOOL
_user32.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
_user32.UnregisterHotKey.restype = wintypes.BOOL
_kernel32.GetCurrentThreadId.restype = wintypes.DWORD

log = logging.getLogger(__name__)
_HOTKEY_ID = 0x5256  # arbitrary, unique within this thread


class _Filter(QAbstractNativeEventFilter):
    def __init__(self, owner: "GlobalHotkey") -> None:
        super().__init__()
        self._owner = owner

    def nativeEventFilter(self, event_type, message):
        try:
            if bytes(event_type) == b"windows_generic_MSG":
                msg = wintypes.MSG.from_address(int(message))
                if msg.message == WM_HOTKEY and msg.wParam == _HOTKEY_ID:
                    self._owner.triggered.emit()
                    return True, 0
        except Exception:      # an exception here would escape into Qt's event loop
            log.exception("Native event filter failed")
        return False, 0


class GlobalHotkey(QObject):
    triggered = Signal()

    def __init__(self, parent=None, modifiers: int = MOD_NOREPEAT, vk: int = VK_SPACE) -> None:
        super().__init__(parent)
        self._modifiers = modifiers
        self._vk = vk
        self._registered = False
        self._filter: _Filter | None = None

    def register(self) -> bool:
        if self._registered:
            return True
        # hWnd NULL: the hotkey is tied to this thread and WM_HOTKEY is posted to its queue.
        ok = _user32.RegisterHotKey(None, _HOTKEY_ID, self._modifiers, self._vk)
        if not ok:
            log.warning("RegisterHotKey failed (vk=0x%X): %s", self._vk,
                        ctypes.WinError(ctypes.get_last_error()))
            return False
        app = QCoreApplication.instance()
        if app is None:
            _user32.UnregisterHotKey(None, _HOTKEY_ID)
            log.warning("No QCoreApplication; hotkey not installed")
            return False
        self._filter = _Filter(self)
        app.installNativeEventFilter(self._filter)
        self._registered = True
        return True

    def unregister(self) -> None:
        if not self._registered:
            return
        try:
            if not _user32.UnregisterHotKey(None, _HOTKEY_ID):
                log.warning("UnregisterHotKey failed: %s", ctypes.WinError(ctypes.get_last_error()))
        finally:
            app = QCoreApplication.instance()
            if app is not None and self._filter is not None:
                app.removeNativeEventFilter(self._filter)
            self._filter = None
            self._registered = False
