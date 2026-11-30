"""Big number shown on the physical monitor for a few seconds ("Identify")."""
from __future__ import annotations

import logging

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QGuiApplication, QScreen
from PySide6.QtWidgets import QLabel, QWidget

from ..models.display import Monitor

log = logging.getLogger(__name__)
_open: list["_Overlay"] = []      # keep references alive until they close


class _Overlay(QWidget):
    def __init__(self, screen: QScreen, number: int) -> None:
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
                         | Qt.WindowType.Tool | Qt.WindowType.WindowTransparentForInput)
        self.setScreen(screen)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setGeometry(screen.geometry())
        label = QLabel(str(number), self)
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        side = min(screen.geometry().width(), screen.geometry().height()) // 3
        label.setFixedSize(side, side)
        label.setStyleSheet(
            f"background: rgba(20,22,26,215); color: white; border: 4px solid #4c8dff;"
            f"border-radius: {side // 6}px; font-size: {side // 2}px; font-weight: 700;")
        label.move((self.width() - side) // 2, (self.height() - side) // 2)
        QTimer.singleShot(2500, self.close)

    def closeEvent(self, event) -> None:
        if self in _open:
            _open.remove(self)
        super().closeEvent(event)


def _screen_for(mon: Monitor) -> QScreen | None:
    screens = QGuiApplication.screens()
    for s in screens:
        if s.name().lower() == mon.device_name.lower():
            return s
    for s in screens:
        g, r = s.geometry(), s.devicePixelRatio()
        if abs(g.x() * r - mon.x) <= 2 and abs(g.y() * r - mon.y) <= 2:
            return s
    return None


def identify(monitors: list[Monitor]) -> int:
    """Show numbers on the given monitors. Returns how many screens were found."""
    shown = 0
    for mon in monitors:
        if not (mon.connected and mon.active):
            continue
        screen = _screen_for(mon)
        if screen is None:
            continue
        try:
            overlay = _Overlay(screen, mon.number)
            _open.append(overlay)
            overlay.show()
        except Exception:
            log.exception("Could not show the identify overlay for %s", mon.device_name)
            continue
        shown += 1
    return shown
