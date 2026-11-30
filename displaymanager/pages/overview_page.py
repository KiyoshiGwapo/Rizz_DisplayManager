"""Overview: display mode switcher + a card per detected monitor."""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (QGridLayout, QHBoxLayout, QLabel, QPushButton, QScrollArea,
                               QVBoxLayout, QWidget)

from ..state import AppState
from ..ui import icons
from ..ui.identify_overlay import identify
from ..ui.widgets.monitor_card import MonitorCard


class OverviewPage(QWidget):
    modeRequested = Signal(str, str)      # kind ("extend"|"duplicate"|"only"), device
    configureRequested = Signal(str)

    def __init__(self, state: AppState, parent=None) -> None:
        super().__init__(parent)
        self.state = state
        self._cards: list[MonitorCard] = []
        self._cols = 0

        title = QLabel("Overview")
        title.setObjectName("h1")
        self.subtitle = QLabel()
        self.subtitle.setObjectName("muted")
        identify_btn = QPushButton("Identify displays")
        identify_btn.clicked.connect(lambda: identify(self.state.active))
        refresh_btn = QPushButton("Refresh")
        icons.set_button_icon(identify_btn, "identify")
        icons.set_button_icon(refresh_btn, "refresh")
        refresh_btn.clicked.connect(lambda: self.state.refresh(reset_pending=True))

        head = QHBoxLayout()
        col = QVBoxLayout()
        col.addWidget(title)
        col.addWidget(self.subtitle)
        head.addLayout(col, 1)
        head.addWidget(refresh_btn)
        head.addWidget(identify_btn)

        mode_title = QLabel("Display mode")
        mode_title.setObjectName("h2")
        self.mode_row = QHBoxLayout()
        self.mode_row.setSpacing(8)

        cards_title = QLabel("Connected displays")
        cards_title.setObjectName("h2")
        self.grid = QGridLayout()
        self.grid.setSpacing(14)
        holder = QWidget()
        holder_lay = QVBoxLayout(holder)
        holder_lay.setContentsMargins(0, 0, 0, 0)
        holder_lay.addLayout(self.grid)
        holder_lay.addStretch(1)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setWidget(holder)
        self._scroll = scroll

        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 24, 28, 16)
        lay.setSpacing(12)
        lay.addLayout(head)
        lay.addWidget(mode_title)
        lay.addLayout(self.mode_row)
        lay.addWidget(cards_title)
        lay.addWidget(scroll, 1)

        state.monitorsChanged.connect(self.rebuild)
        state.selectionChanged.connect(lambda _d: self._update_cards())
        state.themeChanged.connect(self._update_cards)
        self.rebuild()

    # ------------------------------------------------------------ content
    def rebuild(self) -> None:
        st = self.state
        n_conn = len(st.connected)
        self.subtitle.setText(f"{n_conn} display{'' if n_conn == 1 else 's'} connected  ·  "
                              f"Current mode: {st.mode_label}")
        self._rebuild_modes()
        while len(self._cards) < len(st.monitors):
            card = MonitorCard(st)
            card.selected.connect(st.select)
            card.configure.connect(self.configureRequested)
            self._cards.append(card)
        for card in self._cards[len(st.monitors):]:
            card.setParent(None)
            card.deleteLater()
        del self._cards[len(st.monitors):]
        self._update_cards()
        self._relayout(force=True)

    def _update_cards(self) -> None:
        for card, mon in zip(self._cards, self.state.monitors):
            card.set_monitor(mon, mon.device_name == self.state.selected)

    def _rebuild_modes(self) -> None:
        while self.mode_row.count():
            item = self.mode_row.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        st = self.state
        multi = len(st.connected) >= 2
        current = st.mode_label
        self._mode_button("Extend displays", "extend", "", multi, current == "Extend")
        self._mode_button("Duplicate displays", "duplicate", "", multi, current == "Duplicate")
        for m in st.connected:
            only = len(st.active) == 1 and m.active
            self._mode_button(f"Show only on Display {m.number}", "only", m.device_name, multi, only)
        self.mode_row.addStretch(1)

    def _mode_button(self, text: str, kind: str, device: str, enabled: bool, checked: bool) -> None:
        btn = QPushButton(text)
        icons.set_button_icon(btn, {"extend": "extend", "duplicate": "duplicate"}.get(kind, "monitor"))
        btn.setCheckable(True)
        btn.setChecked(checked)
        btn.setEnabled(enabled)
        btn.clicked.connect(lambda _=False, k=kind, d=device: self._request(k, d))
        self.mode_row.addWidget(btn)

    def _request(self, kind: str, device: str) -> None:
        self.modeRequested.emit(kind, device)
        self._rebuild_modes()      # un-tick the button if the user cancelled

    # ------------------------------------------------------------- layout
    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._relayout()

    def _relayout(self, force: bool = False) -> None:
        cols = max(1, (self._scroll.viewport().width() - 8) // 290)
        if cols == self._cols and not force:
            return
        self._cols = cols
        for card in self._cards:
            self.grid.removeWidget(card)
        for i, card in enumerate(self._cards):
            self.grid.addWidget(card, i // cols, i % cols)
        for c in range(cols):
            self.grid.setColumnStretch(c, 1)
