"""Global release hotkey on X11 via XGrabKey (python-xlib). Default key: Space, no modifiers.

Used by Remote View to leave capture mode. Xlib is imported lazily so this module
loads on any OS; any import or X failure makes register() return False.
"""
from __future__ import annotations

import logging

from PySide6.QtCore import QObject, QSocketNotifier, Signal

log = logging.getLogger(__name__)

_KEYSYM_SPACE = 0x0020


class GlobalHotkey(QObject):
    triggered = Signal()

    def __init__(self, parent=None, *args, **kwargs) -> None:
        super().__init__(parent)
        self._display = None
        self._keycode = 0
        self._mods: list[int] = []
        self._notifier: QSocketNotifier | None = None
        self._registered = False
        self._dead = False

    def register(self) -> bool:
        if self._registered:
            return True
        disp = None
        grabbed: list[int] = []
        root = None
        keycode = 0
        try:
            from Xlib import X, display
            disp = display.Display()
            root = disp.screen().root
            keycode = disp.keysym_to_keycode(_KEYSYM_SPACE)
            mods = [0, X.LockMask, X.Mod2Mask, X.LockMask | X.Mod2Mask]
            failed: list = []
            for m in mods:
                root.grab_key(keycode, m, True, X.GrabModeAsync, X.GrabModeAsync,
                              onerror=lambda err, req: failed.append(err))
                grabbed.append(m)
            disp.sync()
            if failed:
                log.warning("XGrabKey failed (key already grabbed?): %s", failed[0])
                self._cleanup(disp, root, keycode, grabbed)
                return False
            self._notifier = QSocketNotifier(disp.fileno(), QSocketNotifier.Type.Read, self)
            self._notifier.activated.connect(self._on_readable)
            self._display, self._keycode, self._mods = disp, keycode, grabbed
            self._dead = False
            self._registered = True
            return True
        except Exception:
            log.warning("Could not register the X11 hotkey", exc_info=True)
            if disp is not None and root is not None:
                self._cleanup(disp, root, keycode, grabbed)
            return False

    @staticmethod
    def _cleanup(disp, root, keycode, mods) -> None:
        for m in mods:
            try:
                root.ungrab_key(keycode, m)
            except Exception:
                pass
        try:
            disp.sync()
        except Exception:
            pass
        try:
            disp.close()
        except Exception:
            pass

    def _on_readable(self, *_args) -> None:
        disp = self._display
        if disp is None or self._dead:
            return
        try:
            from Xlib import X
            while disp.pending_events():
                ev = disp.next_event()
                if ev.type == X.KeyPress and ev.detail == self._keycode:
                    self.triggered.emit()
        except Exception:
            # The connection is unusable: stop polling it, and end control mode once
            # so the user is never stuck without a working release key.
            log.exception("Reading X events failed")
            self._dead = True
            try:
                if self._notifier is not None:
                    self._notifier.setEnabled(False)
            except Exception:
                log.exception("Could not disable the X event notifier")
            self.triggered.emit()

    def unregister(self) -> None:
        if not self._registered:
            return
        try:
            if self._notifier is not None:
                self._notifier.setEnabled(False)
                self._notifier.deleteLater()
        except Exception:
            log.exception("Could not stop the X event notifier")
        finally:
            self._notifier = None
            if self._display is not None:
                try:
                    root = self._display.screen().root
                    self._cleanup(self._display, root, self._keycode, self._mods)
                except Exception:
                    log.exception("Could not release the X11 hotkey")
            self._display = None
            self._registered = False
