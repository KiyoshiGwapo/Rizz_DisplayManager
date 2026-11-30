"""Overview card: monitor thumbnail + name, resolution and status tags."""
from __future__ import annotations

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from ...models.display import Monitor
from ...state import AppState
from .. import icons


class MonitorThumb(QWidget):
    """Small rectangle with the monitor's aspect ratio and number."""

    def __init__(self, state: AppState, parent=None) -> None:
        super().__init__(parent)
        self.state = state
        self.monitor: Monitor | None = None
        self.setFixedHeight(96)

    def set_monitor(self, monitor: Monitor) -> None:
        self.monitor = monitor
        self.update()

    def paintEvent(self, _event) -> None:
        m, t = self.monitor, self.state.theme
        if not m:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        aspect = (m.width / m.height) if m.active and m.height else 16 / 9
        h = self.height() - 8
        w = min(h * aspect, self.width() - 8)
        h = w / aspect
        rect = QRectF((self.width() - w) / 2, (self.height() - h) / 2, w, h)
        if m.active:
            fill, pen = QColor(t.accent), QPen(QColor(t.text), 2 if m.primary else 0)
        else:
            fill, pen = QColor(t.surface2), QPen(QColor(t.border), 2, Qt.PenStyle.DashLine)
        p.setPen(pen)
        p.setBrush(fill)
        p.drawRoundedRect(rect, 8, 8)
        p.setPen(QColor(t.accent_text if m.active else t.muted))
        font = QFont(self.font())
        font.setPointSizeF(max(10.0, h / 3.2))
        font.setBold(True)
        p.setFont(font)
        p.drawText(rect, Qt.AlignmentFlag.AlignCenter, str(m.number))


class MonitorCard(QFrame):
    selected = Signal(str)
    configure = Signal(str)

    def __init__(self, state: AppState, parent=None) -> None:
        super().__init__(parent)
        self.state = state
        self.device = ""
        self.setObjectName("card")
        self.setMinimumWidth(260)

        self.thumb = MonitorThumb(state)
        self.title = QLabel()
        self.title.setObjectName("h2")
        self.title.setWordWrap(True)
        self.detail = QLabel()
        self.detail.setObjectName("muted")
        self.tags = QHBoxLayout()
        self.tags.setSpacing(6)
        self.button = QPushButton("Configure")
        icons.set_button_icon(self.button, "configure")
        self.button.clicked.connect(lambda: self.configure.emit(self.device))

        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 16, 16, 16)
        lay.setSpacing(8)
        for w in (self.thumb, self.title, self.detail):
            lay.addWidget(w)
        lay.addLayout(self.tags)
        lay.addStretch(1)
        lay.addWidget(self.button)

    def set_monitor(self, m: Monitor, is_selected: bool) -> None:
        self.device = m.device_name
        self.thumb.set_monitor(m)
        self.title.setText(f"{m.number}  ·  {m.name}")
        if m.connected and m.active:
            self.detail.setText(f"{m.width} × {m.height} @ {m.refresh} Hz")
        elif m.connected:
            self.detail.setText("Turned off — use Extend to turn it on")
        else:
            self.detail.setText("Not connected")
        while self.tags.count():
            item = self.tags.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        if m.primary:
            self._tag("Primary", "tagAccent")
        status_style = {"Active": "tagOk", "Inactive": "tagWarn", "Disconnected": "tagBad"}[m.status]
        self._tag(m.status, status_style)
        if m.connection:
            self._tag(m.connection, "tag")
        self.tags.addStretch(1)
        self.button.setEnabled(m.connected and m.active)
        self.setProperty("selected", is_selected)
        self.style().unpolish(self)
        self.style().polish(self)

    def _tag(self, text: str, style: str) -> None:
        label = QLabel(text)
        label.setObjectName(style)
        self.tags.addWidget(label)

    def mousePressEvent(self, event) -> None:
        if self.device:
            self.selected.emit(self.device)
        super().mousePressEvent(event)
