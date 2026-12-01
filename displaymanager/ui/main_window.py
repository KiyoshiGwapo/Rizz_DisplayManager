"""Main window: sidebar + pages + Apply/Cancel bar."""
from __future__ import annotations

from PySide6.QtCore import QTimer
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (QApplication, QFrame, QHBoxLayout, QLabel, QMainWindow,
                               QMessageBox, QPushButton, QStackedWidget, QVBoxLayout, QWidget)

from ..pages.about_page import AboutPage
from ..pages.arrangement_page import ArrangementPage
from ..pages.connections_page import ConnectionsPage
from ..pages.live_wall_page import LiveWallPage
from ..pages.overview_page import OverviewPage
from ..pages.remote_view_page import RemoteViewPage
from ..pages.settings_page import SettingsPage
from ..state import AppState
from .safe_apply import SafeApplier
from . import icons
from .sidebar import Sidebar
from .theme import build_stylesheet


class MainWindow(QMainWindow):
    def __init__(self, state: AppState) -> None:
        super().__init__()
        self.state = state
        self.applier = SafeApplier(state, self)
        self.setWindowTitle("Display Manager")
        self.resize(1100, 720)
        self.setMinimumSize(760, 520)

        self.sidebar = Sidebar()
        self.overview = OverviewPage(state)
        self.settings_page = SettingsPage(state)
        self.arrangement = ArrangementPage(state)
        self.stack = QStackedWidget()
        self.live_wall = LiveWallPage(state)
        self.remote_view = RemoteViewPage(state)
        self.connections = ConnectionsPage(state)
        for page in (self.overview, self.settings_page, self.arrangement,
                     self.live_wall, self.remote_view, self.connections, AboutPage()):
            self.stack.addWidget(page)

        self.status = QLabel("")
        self.status.setObjectName("muted")
        self.bar = QFrame()
        self.bar.setObjectName("actionBar")
        bar_lay = QHBoxLayout(self.bar)
        bar_lay.setContentsMargins(28, 12, 28, 12)
        self.bar_text = QLabel("You have changes that are not applied yet.")
        cancel = QPushButton("Cancel")
        apply_btn = QPushButton("Apply Changes")
        apply_btn.setObjectName("primary")
        icons.set_button_icon(cancel, "cancel")
        icons.set_button_icon(apply_btn, "apply")
        cancel.clicked.connect(state.cancel_pending)
        apply_btn.clicked.connect(self.apply_pending)
        bar_lay.addWidget(self.bar_text, 1)
        bar_lay.addWidget(cancel)
        bar_lay.addWidget(apply_btn)
        self.bar.hide()

        right = QVBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(0)
        right.addWidget(self.stack, 1)
        right.addWidget(self.status)
        right.addWidget(self.bar)
        root = QWidget()
        outer = QHBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        outer.addWidget(self.sidebar)
        outer.addLayout(right, 1)
        self.setCentralWidget(root)

        self.sidebar.navigated.connect(self.stack.setCurrentIndex)
        self.sidebar.themeToggled.connect(state.toggle_theme)
        self.live_wall.monitorOpened.connect(self._open_remote)
        self.overview.modeRequested.connect(self.request_mode)
        self.connections.modeRequested.connect(self.request_mode)
        self.overview.configureRequested.connect(self._configure)
        state.themeChanged.connect(self._apply_theme)
        state.pendingChanged.connect(self._sync_bar)
        state.message.connect(self.status.setText)

        self._apply_theme()
        state.refresh(reset_pending=True)

        # Poll for hot-plug / external changes; also react to Qt screen events.
        self._timer = QTimer(self)
        self._timer.timeout.connect(lambda: state.refresh())
        self._timer.start(2500)
        app = QGuiApplication.instance()
        for sig in (app.screenAdded, app.screenRemoved):
            sig.connect(lambda *_: QTimer.singleShot(600, lambda: state.refresh()))

    # ------------------------------------------------------------ helpers
    def _apply_theme(self) -> None:
        QApplication.instance().setStyleSheet(build_stylesheet(self.state.theme))
        icons.apply_theme(self.state.theme)
        self.sidebar.apply_theme(self.state.theme)

    def _sync_bar(self) -> None:
        self.bar.setVisible(self.state.has_pending)

    def _configure(self, device: str) -> None:
        self.state.select(device)
        self.sidebar.select(1)
        self.stack.setCurrentIndex(1)

    def _open_remote(self, device: str) -> None:
        self.remote_view.show_device(device)
        self.sidebar.select(4)
        self.stack.setCurrentIndex(4)

    # ------------------------------------------------------------ actions
    def apply_pending(self) -> None:
        changes = self.state.describe_changes()
        text = "\n".join(f"• {c}" for c in changes) or "• Display layout changed"
        if not self._confirm("Apply these changes?",
                             f"{text}\n\nYour screens may flicker or go blank for a moment. "
                             "You can revert afterwards."):
            return
        layout = self.state.pending.copy()
        self.applier.run(lambda: self.state.service.apply_layout(layout))

    def request_mode(self, kind: str, device: str) -> None:
        svc = self.state.service
        if kind == "extend":
            what, action = "extend your desktop across all displays", svc.set_extend
        elif kind == "duplicate":
            what, action = "show the same picture on all displays", svc.set_duplicate
        elif kind == "safe":
            self._request_safe(device)
            return
        else:
            mon = self.state.monitor(device)
            num = mon.number if mon else "?"
            what, action = f"turn off every display except Display {num}", lambda: svc.show_only(device)
        if not self._confirm("Change display mode?",
                             f"This will {what}. Screens may flicker or go blank for a moment, "
                             "and you'll be asked to confirm."):
            return
        self.applier.run(action)

    def _request_safe(self, device: str) -> None:
        from ..utils.connection_doctor import safe_mode
        svc = self.state.service
        mon = self.state.monitor(device)
        mode = None
        if mon:
            try:
                mode = safe_mode(svc.supported_modes(mon))
            except Exception:
                mode = None
        if mode is None:
            self.state.message.emit("No picture size that TVs usually accept was found.")
            return
        what = (f"set Display {mon.number} to a picture size most TVs accept "
                f"({mode.width}×{mode.height} at {mode.refresh} Hz)")
        if not self._confirm("Change display mode?",
                             f"This will {what}. Screens may flicker or go blank for a moment, "
                             "and you'll be asked to confirm."):
            return
        if self.applier.run(lambda: svc.set_safe_mode(device)):
            self.connections.clear_no_signal()

    def _confirm(self, title: str, text: str) -> bool:
        box = QMessageBox(QMessageBox.Icon.Question, title, text,
                          QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel, self)
        box.setDefaultButton(QMessageBox.StandardButton.Cancel)
        return box.exec() == QMessageBox.StandardButton.Yes
