"""Remote View: see one extended display live and control it with the mouse."""
from __future__ import annotations

from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from ..models.display import Capabilities
from ..services.capture_service import ScreenGrabber
from ..state import AppState
from ..ui import icons
from ..ui.widgets.remote_view_widget import RemoteViewWidget

_IDLE = "Click Take control or click the preview to control that display. Press Space to release."
_CONTROLLING = ("Controlling the display: your mouse is locked to it. Press Space to release "
                "(Space can't be typed while controlling).")
_NO_HOTKEY = "Space could not be reserved as the release key; control not started."
_FAILED = "Control could not be started."


class RemoteViewPage(QWidget):
    def __init__(self, state: AppState, parent=None) -> None:
        super().__init__(parent)
        self.state = state
        self._device = ""

        title = QLabel("Remote View")
        title.setObjectName("h1")
        hint = QLabel("Watch one of your extended displays here and take over its mouse "
                      "from here.")
        hint.setObjectName("muted")
        hint.setWordWrap(True)

        self.picker = QComboBox()
        self.picker.currentIndexChanged.connect(self._on_pick)
        self.toggle_btn = QPushButton("Take control")
        self.toggle_btn.setObjectName("primary")
        icons.set_button_icon(self.toggle_btn, "pointer")
        self.toggle_btn.clicked.connect(self._toggle)

        self.view = RemoteViewWidget(state)
        self.view.controlChanged.connect(self._on_control)
        self.grabber = ScreenGrabber(self)
        self.grabber.frame.connect(self.view.set_frame)
        self.grabber.failed.connect(self._on_capture_failed)

        self.warning = QLabel("")
        self.warning.setObjectName("muted")
        self.warning.setWordWrap(True)
        self.status = QLabel(_IDLE)
        self.status.setObjectName("muted")
        self.status.setWordWrap(True)
        note = QLabel("A black picture can mean protected video or the lock screen. Windows running as "
                      "administrator ignore input unless Display Manager is also run as administrator.")
        note.setObjectName("muted")
        note.setWordWrap(True)

        row = QHBoxLayout()
        row.addWidget(self.picker, 1)
        row.addWidget(self.toggle_btn)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 24, 28, 16)
        lay.setSpacing(12)
        lay.addWidget(title)
        lay.addWidget(hint)
        lay.addLayout(row)
        lay.addWidget(self.view, 1)
        lay.addWidget(self.warning)
        lay.addWidget(self.status)
        lay.addWidget(note)

        state.monitorsChanged.connect(self._on_monitors)
        self._fill_picker()

    @property
    def _caps(self) -> Capabilities:
        svc = getattr(self.state, "service", None)
        return getattr(svc, "capabilities", None) or Capabilities()

    # ------------------------------------------------------------ picker
    def _fill_picker(self, default_first: bool = True) -> None:
        self.picker.blockSignals(True)
        self.picker.clear()
        for m in self.state.active:
            self.picker.addItem(f"Display {m.number} - {m.name}", m.device_name)
        idx = self.picker.findData(self._device)
        self.picker.setCurrentIndex(idx if idx >= 0 else (0 if default_first and self.picker.count() else -1))
        self.picker.blockSignals(False)
        self._device = self.picker.currentData() or ""
        self._apply_target()

    def show_device(self, device: str) -> None:
        idx = self.picker.findData(device)
        if idx >= 0:
            self.picker.setCurrentIndex(idx)

    def _on_pick(self, _i: int) -> None:
        self.view.end_control()
        self._device = self.picker.currentData() or ""
        self._apply_target()

    def _on_monitors(self) -> None:
        gone = self.state.monitor(self._device) is None or self._device not in {
            m.device_name for m in self.state.active}
        if gone:
            self.view.end_control()
            self.view.clear()
            self._device = ""      # chosen display vanished: make the user pick again
        self._fill_picker(default_first=not gone)

    def _apply_target(self) -> None:
        mon = self.state.monitor(self._device) if self._device else None
        if mon is None:
            self.view.clear()
            self.grabber.set_target(0, 0, 0, 0)
            self.toggle_btn.setEnabled(False)
            self.warning.setText("" if self._caps.can_capture else self._caps.reason)
            return
        rect = (mon.x, mon.y, mon.width, mon.height)
        if rect != self.view.monitor_rect and self.view.controlling:
            self.view.end_control()     # geometry changed under us: do not inject stale coordinates
        self.view.set_monitor_rect(*rect)
        self.grabber.set_target(*rect)
        caps = self._caps
        self.view.control_allowed = caps.can_control
        self.toggle_btn.setEnabled(caps.can_control)
        if caps.can_capture and caps.can_control:
            self._update_warning(rect)
        else:
            self.warning.setText(caps.reason)

    def _update_warning(self, rect) -> None:
        win = self.window()
        x, y, w, h = rect
        c = win.frameGeometry().center() if win is not None and win is not self else None
        if c is not None and x <= c.x() < x + w and y <= c.y() < y + h:
            self.warning.setText("This is the display Display Manager is on.")
        else:
            self.warning.setText("")

    # ----------------------------------------------------------- control
    def _toggle(self) -> None:
        if self.view.controlling:
            self.view.end_control()
        else:
            if not self.view.begin_control():
                self.status.setText(_FAILED if self.view.hotkey_ok else _NO_HOTKEY)

    def _on_control(self, on: bool) -> None:
        self.toggle_btn.setText("Release control" if on else "Take control")
        if on:
            self.status.setText(_CONTROLLING)
        else:
            self.status.setText(_IDLE)

    def _on_capture_failed(self, message: str) -> None:
        self.view.end_control()          # a frozen preview must not leave the mouse locked
        self.warning.setText(message)

    # --------------------------------------------------------- visibility
    def showEvent(self, e) -> None:
        self._apply_target()
        if self._caps.can_capture:
            self.grabber.start()
        super().showEvent(e)

    def hideEvent(self, e) -> None:
        self.grabber.stop()
        self.view.end_control()
        super().hideEvent(e)
