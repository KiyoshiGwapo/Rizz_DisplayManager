"""Drag-and-drop canvas for arranging monitors. Edits the pending layout only."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from ...state import AppState
from ...utils.geometry import Rect, snap_position


class ArrangementCanvas(QWidget):
    def __init__(self, state: AppState, parent=None) -> None:
        super().__init__(parent)
        self.state = state
        self.setMinimumSize(420, 300)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self._drag: tuple[str, int, int] | None = None          # device, world x, world y
        self._grab = QPointF()                                  # world offset of the grab point
        self._xf: tuple[float, float, float] | None = None      # frozen (scale, ox, oy) while dragging
        state.pendingChanged.connect(self.update)
        state.selectionChanged.connect(lambda _d: self.update())
        state.themeChanged.connect(self.update)

    # ----------------------------------------------------------- geometry
    def _rects(self) -> dict[str, Rect]:
        out = {}
        for dev, c in self.state.pending.configs.items():
            if c.enabled:
                out[dev] = Rect(c.x, c.y, c.width, c.height)
        if self._drag:
            dev, x, y = self._drag
            r = out[dev]
            out[dev] = Rect(x, y, r.w, r.h)
        return out

    def _transform(self, rects: dict[str, Rect]) -> tuple[float, float, float]:
        if self._xf:
            return self._xf
        if not rects:
            return 1.0, 0.0, 0.0
        left = min(r.x for r in rects.values())
        top = min(r.y for r in rects.values())
        right = max(r.right for r in rects.values())
        bottom = max(r.bottom for r in rects.values())
        pad = max(right - left, bottom - top) * 0.25          # room to drag outwards
        left, top, right, bottom = left - pad, top - pad, right + pad, bottom + pad
        scale = min((self.width() - 24) / (right - left), (self.height() - 24) / (bottom - top))
        ox = (self.width() - (right - left) * scale) / 2 - left * scale
        oy = (self.height() - (bottom - top) * scale) / 2 - top * scale
        return scale, ox, oy

    def _screen_rect(self, r: Rect, xf) -> QRectF:
        s, ox, oy = xf
        return QRectF(r.x * s + ox, r.y * s + oy, r.w * s, r.h * s)

    # -------------------------------------------------------------- paint
    def paintEvent(self, _event) -> None:
        t = self.state.theme
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(QColor(t.border), 1))
        p.setBrush(QColor(t.surface))
        p.drawRoundedRect(self.rect().adjusted(0, 0, -1, -1), 14, 14)

        rects = self._rects()
        if self.state.is_duplicate:
            p.setPen(QColor(t.muted))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter,
                       "Displays are duplicated.\nSwitch to Extend on the Overview page to arrange them.")
            return
        if not rects:
            p.setPen(QColor(t.muted))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "No active displays")
            return

        xf = self._transform(rects)
        for dev, r in rects.items():
            mon = self.state.monitor(dev)
            sr = self._screen_rect(r, xf).adjusted(1, 1, -1, -1)
            is_sel = dev == self.state.selected
            is_primary = dev == self.state.pending.primary
            p.setBrush(QColor(t.accent) if is_sel else QColor(t.surface2))
            p.setPen(QPen(QColor(t.accent if is_primary or is_sel else t.border), 3 if is_primary else 2))
            p.drawRoundedRect(sr, 8, 8)

            fg = QColor(t.accent_text if is_sel else t.text)
            p.setPen(fg)
            big = QFont(self.font())
            big.setPointSizeF(max(12.0, min(sr.height() / 3, 40)))
            big.setBold(True)
            p.setFont(big)
            number = mon.number if mon else dev[-1]
            p.drawText(sr, Qt.AlignmentFlag.AlignCenter, str(number))
            small = QFont(self.font())
            small.setPointSizeF(8.5)
            p.setFont(small)
            label = f"{r.w}×{r.h}" + ("  ·  Primary" if is_primary else "")
            p.drawText(sr.adjusted(6, 0, -6, -8), Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignBottom, label)

    # -------------------------------------------------------------- mouse
    def _hit(self, pos: QPointF) -> str | None:
        rects = self._rects()
        xf = self._transform(rects)
        for dev in reversed(list(rects)):
            if self._screen_rect(rects[dev], xf).contains(pos):
                return dev
        return None

    def mousePressEvent(self, event) -> None:
        if event.button() != Qt.MouseButton.LeftButton:
            return
        dev = self._hit(event.position())
        if not dev:
            return
        self.state.select(dev)
        if self.state.is_duplicate:
            return
        rects = self._rects()
        self._xf = self._transform(rects)
        s, ox, oy = self._xf
        r = rects[dev]
        self._grab = QPointF((event.position().x() - ox) / s - r.x, (event.position().y() - oy) / s - r.y)
        self._drag = (dev, r.x, r.y)
        self.state.busy = True
        self.setCursor(Qt.CursorShape.ClosedHandCursor)

    def mouseMoveEvent(self, event) -> None:
        if not self._drag:
            self.setCursor(Qt.CursorShape.OpenHandCursor if self._hit(event.position()) and not self.state.is_duplicate
                           else Qt.CursorShape.ArrowCursor)
            return
        dev = self._drag[0]
        s, ox, oy = self._xf
        wx = round((event.position().x() - ox) / s - self._grab.x())
        wy = round((event.position().y() - oy) / s - self._grab.y())
        cfg = self.state.pending.configs[dev]
        others = [Rect(c.x, c.y, c.width, c.height) for d, c in self.state.pending.configs.items()
                  if d != dev and c.enabled]
        x, y = snap_position(wx, wy, cfg.width, cfg.height, others, threshold=int(60 / max(s, 0.01) * 0.3))
        self._drag = (dev, x, y)
        self.update()

    def mouseReleaseEvent(self, event) -> None:
        if not self._drag:
            return
        dev, x, y = self._drag
        self._drag = None
        self._xf = None
        self.state.busy = False
        self.setCursor(Qt.CursorShape.ArrowCursor)
        self.state.move_monitor(dev, x, y)
        self.update()
