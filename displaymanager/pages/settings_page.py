"""Display Settings: resolution, orientation, refresh rate, primary, identify."""
from __future__ import annotations

from PySide6.QtWidgets import (QCheckBox, QComboBox, QFormLayout, QFrame, QHBoxLayout, QLabel,
                               QPushButton, QSpinBox, QVBoxLayout, QWidget)

from ..models.display import Orientation
from ..state import AppState
from ..ui import icons
from ..ui.identify_overlay import identify


class SettingsPage(QWidget):
    def __init__(self, state: AppState, parent=None) -> None:
        super().__init__(parent)
        self.state = state
        self._loading = False

        title = QLabel("Display Settings")
        title.setObjectName("h1")
        self.picker = QComboBox()
        self.picker.currentIndexChanged.connect(self._picked)
        self.notice = QLabel()
        self.notice.setObjectName("muted")
        self.notice.setWordWrap(True)

        self.resolution = QComboBox()
        self.refresh = QComboBox()
        self.orientation = QComboBox()
        for o in Orientation:
            self.orientation.addItem(o.label, int(o))
        self.resolution.currentIndexChanged.connect(self._resolution_changed)
        self.refresh.currentIndexChanged.connect(self._refresh_changed)
        self.orientation.currentIndexChanged.connect(self._orientation_changed)

        self.primary_btn = QPushButton("Make this my main display")
        self.primary_btn.clicked.connect(lambda: self.state.set_primary(self.state.selected))
        self.primary_note = QLabel()
        self.primary_note.setObjectName("muted")
        self.identify_btn = QPushButton("Identify this display")
        icons.set_button_icon(self.primary_btn, "star")
        icons.set_button_icon(self.identify_btn, "identify")
        self.identify_btn.clicked.connect(self._identify)

        form = QFormLayout()
        form.setHorizontalSpacing(24)
        form.setVerticalSpacing(14)
        form.addRow("Display", self.picker)
        form.addRow("Resolution", self.resolution)
        form.addRow("Refresh rate", self.refresh)
        form.addRow("Orientation", self.orientation)
        row = QHBoxLayout()
        row.addWidget(self.primary_btn)
        row.addWidget(self.primary_note, 1)
        form.addRow("Main display", row)
        form.addRow("", self.identify_btn)
        self._card = QFrame()
        self._card.setObjectName("card")
        card_lay = QVBoxLayout(self._card)
        card_lay.setContentsMargins(22, 20, 22, 20)
        card_lay.addLayout(form)

        safety = QFrame()
        safety.setObjectName("card")
        sl = QHBoxLayout(safety)
        sl.setContentsMargins(22, 14, 22, 14)
        sl.addWidget(QLabel("Automatically revert after"))
        self.countdown = QSpinBox()
        self.countdown.setRange(5, 60)
        self.countdown.setSuffix(" seconds")
        self.countdown.setValue(state.settings.countdown)
        self.countdown.valueChanged.connect(lambda v: setattr(self.state.settings, "countdown", v))
        sl.addWidget(self.countdown)
        sl.addWidget(QLabel("if you don't confirm a change."), 1)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 24, 28, 16)
        lay.setSpacing(14)
        lay.addWidget(title)
        lay.addWidget(self.notice)
        lay.addWidget(self._card)
        lay.addWidget(safety)
        lay.addStretch(1)

        state.monitorsChanged.connect(self._rebuild_picker)
        state.selectionChanged.connect(lambda _d: self._sync_picker_selection())
        state.pendingChanged.connect(self._load)
        self._rebuild_picker()

    # ----------------------------------------------------------- populate
    def _rebuild_picker(self) -> None:
        self._loading = True
        self.picker.clear()
        for m in self.state.connected:
            self.picker.addItem(f"{m.number} · {m.name}" + ("" if m.active else "  (off)"), m.device_name)
        self._loading = False
        self._sync_picker_selection()

    def _sync_picker_selection(self) -> None:
        self._loading = True
        idx = self.picker.findData(self.state.selected)
        self.picker.setCurrentIndex(max(idx, 0))
        self._loading = False
        self._load()

    def _picked(self) -> None:
        if not self._loading and self.picker.currentData():
            self.state.select(self.picker.currentData())

    def _load(self) -> None:
        st = self.state
        dev = st.selected
        mon, cfg = st.monitor(dev), st.cfg(dev)
        self._loading = True
        try:
            usable = bool(mon and cfg and mon.connected and mon.active)
            for w in (self.resolution, self.refresh, self.orientation, self.primary_btn, self.identify_btn):
                w.setEnabled(usable)
            self.resolution.clear()
            self.refresh.clear()
            if not mon:
                self.notice.setText("No displays were detected.")
                return
            if not mon.connected:
                self.notice.setText("This display is disconnected. Reconnect it to change its settings.")
            elif not mon.active:
                self.notice.setText("This display is turned off. Use “Extend displays” on the Overview page to turn it on.")
            elif st.is_duplicate:
                self.notice.setText("Displays are duplicated: they share one picture, so settings may be limited.")
            else:
                self.notice.setText("Changes are not applied until you press Apply Changes.")
            if not usable:
                return

            modes = st.modes_for(dev)
            nat_w, nat_h = cfg.native_size
            sizes = sorted({(m.width, m.height) for m in modes}, key=lambda s: (-s[0] * s[1], -s[0]))
            if (nat_w, nat_h) not in sizes:
                sizes.insert(0, (nat_w, nat_h))
            for i, (w, h) in enumerate(sizes):
                tag = "  (Recommended)" if i == 0 else ""
                self.resolution.addItem(f"{w} × {h}{tag}", (w, h))
            self.resolution.setCurrentIndex(self.resolution.findData((nat_w, nat_h)))

            rates = sorted({m.refresh for m in modes if (m.width, m.height) == (nat_w, nat_h)}, reverse=True)
            if cfg.refresh not in rates:
                rates.insert(0, cfg.refresh)
            for r in rates:
                self.refresh.addItem(f"{r} Hz", r)
            self.refresh.setCurrentIndex(self.refresh.findData(cfg.refresh))
            self.refresh.setEnabled(len(rates) > 1)

            self.orientation.setCurrentIndex(self.orientation.findData(int(cfg.orientation)))
            is_primary = st.pending.primary == dev
            self.primary_btn.setEnabled(not is_primary)
            self.primary_note.setText("This is your main display." if is_primary else "")
        finally:
            self._loading = False

    # ------------------------------------------------------------- events
    def _resolution_changed(self) -> None:
        data = self.resolution.currentData()
        if not self._loading and data:
            self.state.set_resolution(self.state.selected, *data)

    def _refresh_changed(self) -> None:
        data = self.refresh.currentData()
        if not self._loading and data:
            self.state.set_refresh(self.state.selected, int(data))

    def _orientation_changed(self) -> None:
        data = self.orientation.currentData()
        if not self._loading and data is not None:
            self.state.set_orientation(self.state.selected, Orientation(int(data)))

    def _identify(self) -> None:
        mon = self.state.monitor(self.state.selected)
        if mon:
            identify([mon])
