"""Live Wall: a grid of live thumbnails of every active monitor."""
from __future__ import annotations

from PySide6.QtCore import QPoint, QRect, QSize, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPixmap
from PySide6.QtWidgets import (QFrame, QGridLayout, QLabel, QScrollArea, QSizePolicy,
                               QVBoxLayout, QWidget)

from ..models.display import Capabilities
from ..services.capture_service import MultiGrabber
from ..state import AppState


class _ImageLabel(QWidget):
    """Black canvas that paints the latest frame scaled to fit, keeping aspect."""

    def __init__(self) -> None:
        super().__init__()
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self._pm: QPixmap | None = None

    def set_image(self, img: QImage) -> None:
        self._pm = QPixmap.fromImage(img)
        self.update()

    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("#000000"))
        if self._pm is not None and not self._pm.isNull():
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            scaled = QSize(self._pm.width(), self._pm.height()).scaled(
                self.size(), Qt.AspectRatioMode.KeepAspectRatio)
            r = QRect(QPoint(0, 0), scaled)
            r.moveCenter(self.rect().center())
            p.drawPixmap(r, self._pm)
        p.end()

    def sizeHint(self) -> QSize:
        return QSize(480, 270)

    def minimumSizeHint(self) -> QSize:
        return QSize(320, 180)


class _Tile(QFrame):
    clicked = Signal(str)

    def __init__(self, mon) -> None:
        super().__init__()
        self.setObjectName("card")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.device: str = mon.device_name
        self.has_frame = False
        self.image = _ImageLabel()
        self.title = QLabel(f"Display {mon.number} - {mon.name}")
        sub = f"{mon.width}x{mon.height}"
        if getattr(mon, "primary", False):
            sub += " · Primary"
        self.sub = QLabel(sub)
        self.sub.setObjectName("muted")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(4)
        lay.addWidget(self.image, 1)
        lay.addWidget(self.title)
        lay.addWidget(self.sub)

    def set_frame(self, img: QImage) -> None:
        self.has_frame = True
        self.image.set_image(img)

    def mouseReleaseEvent(self, e) -> None:
        if (e.button() == Qt.MouseButton.LeftButton
                and self.rect().contains(e.position().toPoint())):
            self.clicked.emit(self.device)
        super().mouseReleaseEvent(e)


class LiveWallPage(QWidget):
    monitorOpened = Signal(str)

    def __init__(self, state: AppState, parent=None) -> None:
        super().__init__(parent)
        self.state = state
        self.tiles: dict[str, _Tile] = {}
        self._key: list | None = None

        title = QLabel("Live Wall")
        title.setObjectName("h1")
        hint = QLabel("Every connected display, live. Click one to open it in Remote View.")
        hint.setObjectName("muted")
        hint.setWordWrap(True)

        self.grabber = MultiGrabber(self)
        self.grabber.frame.connect(self._on_frame)
        self.grabber.failed.connect(self._on_failed)

        self._grid_host = QWidget()
        self._grid = QGridLayout(self._grid_host)
        self._grid.setContentsMargins(0, 0, 0, 0)
        self._grid.setSpacing(14)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setWidget(self._grid_host)

        self.empty_label = QLabel("No active displays found.")
        self.empty_label.setObjectName("muted")
        self.status = QLabel("")
        self.status.setObjectName("muted")
        self.status.setWordWrap(True)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 24, 28, 16)
        lay.setSpacing(12)
        lay.addWidget(title)
        lay.addWidget(hint)
        lay.addWidget(self.empty_label)
        lay.addWidget(self.scroll, 1)
        lay.addWidget(self.status)

        state.monitorsChanged.connect(self._rebuild)
        self._rebuild()

    @property
    def _caps(self) -> Capabilities:
        svc = getattr(self.state, "service", None)
        return getattr(svc, "capabilities", None) or Capabilities()

    def _rebuild(self) -> None:
        mons = list(self.state.active)
        self.grabber.set_targets({m.device_name: (m.x, m.y, m.width, m.height) for m in mons})
        key = [(m.device_name, m.number, m.name, m.width, m.height, getattr(m, "primary", False))
               for m in mons]
        if key == self._key:
            return
        self._key = key
        self.status.setText("" if self._caps.can_capture else self._caps.reason)
        for t in self.tiles.values():
            self._grid.removeWidget(t)
            t.setParent(None)
            t.deleteLater()
        self.tiles = {}
        cols = 1 if len(mons) <= 1 else 2
        for i, m in enumerate(mons):
            tile = _Tile(m)
            tile.clicked.connect(self.monitorOpened)
            self.tiles[m.device_name] = tile
            self._grid.addWidget(tile, i // cols, i % cols)
        self.empty_label.setVisible(not mons)
        self.scroll.setVisible(bool(mons))

    def _on_frame(self, device: str, img: QImage) -> None:
        tile = self.tiles.get(device)
        if tile is not None:
            tile.set_frame(img)

    def _on_failed(self, message: str) -> None:
        self.status.setText(message)

    def showEvent(self, e) -> None:
        self._rebuild()
        if self._caps.can_capture:
            self.grabber.start()
        else:
            self.status.setText(self._caps.reason)
        super().showEvent(e)

    def hideEvent(self, e) -> None:
        self.grabber.stop()
        super().hideEvent(e)
