"""Display Arrangement: drag monitors to match how they sit on your desk."""
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from ..state import AppState
from ..ui import icons
from ..ui.identify_overlay import identify
from ..ui.widgets.arrangement_canvas import ArrangementCanvas


class ArrangementPage(QWidget):
    def __init__(self, state: AppState, parent=None) -> None:
        super().__init__(parent)
        self.state = state

        title = QLabel("Display Arrangement")
        title.setObjectName("h1")
        hint = QLabel("Drag a display to where it sits on your desk. Displays snap to each other's edges. "
                      "Press Apply Changes to make it real.")
        hint.setObjectName("muted")
        hint.setWordWrap(True)

        self.canvas = ArrangementCanvas(state)
        self.primary_btn = QPushButton("Make selected display primary")
        self.primary_btn.clicked.connect(lambda: state.set_primary(state.selected))
        identify_btn = QPushButton("Identify displays")
        identify_btn.clicked.connect(lambda: identify(state.active))
        reset_btn = QPushButton("Reset layout")
        icons.set_button_icon(self.primary_btn, "star")
        icons.set_button_icon(identify_btn, "identify")
        icons.set_button_icon(reset_btn, "reset")
        reset_btn.clicked.connect(state.cancel_pending)

        row = QHBoxLayout()
        row.addWidget(self.primary_btn)
        row.addStretch(1)
        row.addWidget(reset_btn)
        row.addWidget(identify_btn)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 24, 28, 16)
        lay.setSpacing(12)
        lay.addWidget(title)
        lay.addWidget(hint)
        lay.addWidget(self.canvas, 1)
        lay.addLayout(row)

        state.pendingChanged.connect(self._sync)
        state.selectionChanged.connect(lambda _d: self._sync())
        self._sync()

    def _sync(self) -> None:
        dev = self.state.selected
        self.primary_btn.setEnabled(dev in self.state.pending.configs and self.state.pending.primary != dev)
