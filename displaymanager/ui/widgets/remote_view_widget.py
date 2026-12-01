"""Preview of one monitor, letterboxed. Control = the real mouse is clipped onto that monitor."""
from __future__ import annotations

import logging

from PySide6.QtCore import QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from ...services import input_service as winput
from ...services.hotkey import GlobalHotkey
from ...utils.remote_map import fit_rect, monitor_to_widget, widget_to_monitor

log = logging.getLogger(__name__)


class RemoteViewWidget(QWidget):
    controlChanged = Signal(bool)

    def __init__(self, state=None, parent=None) -> None:
        super().__init__(parent)
        self.state = state
        self._frame: QImage | None = None
        self._rect = (0, 0, 0, 0)
        self._controlling = False
        self._hotkey: GlobalHotkey | None = None
        self.control_allowed = True    # False when the platform cannot control input
        self.hotkey_ok = True      # False if Space could not be registered
        self.setMouseTracking(True)
        self.setMinimumSize(320, 180)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        if state is not None:
            state.themeChanged.connect(self.update)
        self._saved_cursor: tuple[int, int] | None = None
        self._clipped = False
        self._cursor_pos: tuple[int, int] | None = None
        self._control_timer = QTimer(self)
        self._control_timer.setInterval(30)
        self._control_timer.timeout.connect(self._on_control_tick)
        self._track_timer = QTimer(self)
        self._track_timer.setInterval(30)
        self._track_timer.timeout.connect(self._poll_cursor)

    # ---------------------------------------------------------------- api
    @property
    def monitor_rect(self) -> tuple[int, int, int, int]:
        return self._rect

    def set_monitor_rect(self, x: int, y: int, w: int, h: int) -> None:
        self._rect = (x, y, w, h)
        self.updateGeometry()
        self.update()

    def set_frame(self, img: QImage) -> None:
        had = self._frame
        self._frame = img
        if had is None or had.size() != img.size():
            self.updateGeometry()
        self.update()

    def clear(self) -> None:
        self._frame = None
        self._rect = (0, 0, 0, 0)
        self.updateGeometry()
        self.update()

    @property
    def controlling(self) -> bool:
        return self._controlling

    def begin_control(self, point=None) -> bool:
        """Capture the mouse onto the monitor. Returns False (and stays idle) when it cannot."""
        if self._controlling:
            return True
        if not self.control_allowed:
            return False
        x, y, w, h = self._rect
        if w <= 0 or h <= 0:
            return False
        target = point if point is not None else (x + w // 2, y + h // 2)
        hk = GlobalHotkey()
        hk.triggered.connect(self.end_control)
        try:
            ok = bool(hk.register())
        except Exception:
            log.exception("Registering the release hotkey failed")
            ok = False
        if not ok:
            self.hotkey_ok = False
            return False
        self.hotkey_ok = True
        self._hotkey = hk
        try:
            self._saved_cursor = winput.get_cursor_pos()
            winput.set_cursor_pos(*target)
            self._clipped = True
            winput.clip_cursor(x, y, w, h)
        except Exception:          # OSError from the Win32 calls, ctypes.ArgumentError, ...
            log.exception("Could not start control mode")
            self._cleanup()
            return False
        self._controlling = True
        self._control_timer.start()
        self._track_timer.start()
        self._poll_cursor()
        self.update()
        self.controlChanged.emit(True)
        return True

    def _cleanup(self) -> None:
        """Release everything begin_control set up. Never raises; safe when partially set up."""
        try:
            self._control_timer.stop()
        except Exception:
            log.exception("Could not stop the control timer")
        hk, self._hotkey = self._hotkey, None
        if hk is not None:
            try:
                hk.unregister()
            except Exception:
                log.exception("Could not unregister the release hotkey")
        if self._clipped:
            self._clipped = False
            try:
                winput.unclip_cursor()
            except Exception:
                log.exception("Could not release the cursor clip")
        saved, self._saved_cursor = self._saved_cursor, None
        if saved is not None:
            try:
                winput.set_cursor_pos(*saved)
            except Exception:
                log.exception("Could not restore the cursor position")

    def end_control(self) -> None:
        was = self._controlling
        self._controlling = False
        try:
            self._cleanup()
        except Exception:                      # _cleanup is not meant to raise; never skip the signal
            log.exception("Control cleanup failed")
        finally:
            if was:
                self.update()
                self.controlChanged.emit(False)

    def _on_control_tick(self) -> None:
        if not self._controlling:
            return
        x, y, w, h = self._rect
        try:
            winput.clip_cursor(x, y, w, h)
        except Exception:
            log.warning("Re-applying the cursor clip failed", exc_info=True)
        self._poll_cursor()

    def _poll_cursor(self) -> None:
        try:
            cx, cy = winput.get_cursor_pos()
        except Exception:
            return
        x, y, w, h = self._rect
        pos = (cx, cy) if x <= cx < x + w and y <= cy < y + h else None
        if pos != self._cursor_pos:
            self._cursor_pos = pos
            self.update()

    # -------------------------------------------------------------- input
    def mousePressEvent(self, e) -> None:
        if self._controlling or e.button() != Qt.MouseButton.LeftButton:
            return
        x, y, w, h = self._rect
        pos = e.position()
        pt = widget_to_monitor(pos.x(), pos.y(), self.width(), self.height(), x, y, w, h)
        if pt is not None:
            self.begin_control(pt)

    def closeEvent(self, e) -> None:
        self.end_control()
        super().closeEvent(e)

    def showEvent(self, e) -> None:
        self._track_timer.start()
        super().showEvent(e)

    def hideEvent(self, e) -> None:
        self.end_control()
        self._track_timer.stop()
        super().hideEvent(e)

    def sizeHint(self) -> QSize:
        if self._frame is not None and not self._frame.isNull():
            s = self._frame.size()
            scale = min(1.0, 960 / s.width(), 600 / s.height())
            return QSize(max(1, int(s.width() * scale)), max(1, int(s.height() * scale)))
        return QSize(640, 360)

    # -------------------------------------------------------------- paint
    def _colour(self, name: str, fallback: str) -> QColor:
        theme = getattr(self.state, "theme", None) if self.state is not None else None
        return QColor(getattr(theme, name, fallback))

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.fillRect(self.rect(), self._colour("surface", "#1e1e1e"))
        frame = self._frame
        if frame is None or frame.isNull():
            p.setPen(self._colour("muted", "#888888"))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "No display selected")
            return
        x, y, w, h = fit_rect(frame.width(), frame.height(), self.width(), self.height())
        target = QRectF(x, y, w, h)
        downscale = frame.width() / w if w else 1.0
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, downscale > 2.0)
        p.drawImage(target, frame)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
        p.setPen(QPen(self._colour("accent" if self._controlling else "text", "#ffffff"), 3 if self._controlling else 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(target.adjusted(0.5, 0.5, -0.5, -0.5))
        if self._cursor_pos is not None:
            mx, my, mw, mh = self._rect
            m = monitor_to_widget(*self._cursor_pos, self.width(), self.height(), mx, my, mw, mh)
            if m is not None:
                self._draw_cursor(p, m[0], m[1])

    def _draw_cursor(self, p: QPainter, x: float, y: float) -> None:
        path = QPainterPath()
        path.moveTo(x, y)
        for dx, dy in ((0, 16), (4, 12.5), (7, 18), (9.5, 17), (6.5, 11.5), (11.5, 11.5)):
            path.lineTo(x + dx, y + dy)
        path.closeSubpath()
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setPen(QPen(self._colour("accent", "#ffffff"), 1.2))
        p.setBrush(QColor("#111111"))
        p.drawPath(path)
