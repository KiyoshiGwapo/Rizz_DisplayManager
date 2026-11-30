"""'Keep these settings?' dialog with an automatic-revert countdown."""
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout


from . import icons


class KeepChangesDialog(QDialog):
    """exec() returns Accepted only if the user explicitly clicks Keep."""

    def __init__(self, seconds: int, parent=None) -> None:
        super().__init__(parent, Qt.WindowType.Dialog | Qt.WindowType.WindowStaysOnTopHint
                         | Qt.WindowType.CustomizeWindowHint | Qt.WindowType.WindowTitleHint)
        self.setWindowTitle("Keep these display settings?")
        self.setModal(True)
        self._left = seconds

        title = QLabel("Keep these display settings?")
        title.setObjectName("h2")
        self._info = QLabel()
        self._info.setWordWrap(True)
        hint = QLabel("If you can't see this message, just wait: your previous settings "
                      "come back automatically.")
        hint.setObjectName("muted")
        hint.setWordWrap(True)

        keep = QPushButton("Keep changes")
        keep.setObjectName("primary")
        revert = QPushButton("Revert")
        revert.setDefault(True)          # Enter = safe choice
        icons.set_button_icon(keep, "apply")
        icons.set_button_icon(revert, "reset")
        keep.clicked.connect(self.accept)
        revert.clicked.connect(self.reject)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        buttons.addWidget(revert)
        buttons.addWidget(keep)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 20)
        layout.setSpacing(12)
        for w in (title, self._info, hint):
            layout.addWidget(w)
        layout.addLayout(buttons)
        self.setMinimumWidth(420)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(1000)
        self._update_text()
        revert.setFocus()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        screen = QGuiApplication.primaryScreen()
        if screen:
            geo = self.frameGeometry()
            geo.moveCenter(screen.availableGeometry().center())
            self.move(geo.topLeft())

    def _update_text(self) -> None:
        self._info.setText(f"Reverting to your previous settings in <b>{self._left}</b> second"
                           f"{'' if self._left == 1 else 's'}.")

    def _tick(self) -> None:
        self._left -= 1
        if self._left <= 0:
            self._timer.stop()
            self.reject()
        else:
            self._update_text()

    def done(self, result: int) -> None:
        self._timer.stop()
        super().done(result)
