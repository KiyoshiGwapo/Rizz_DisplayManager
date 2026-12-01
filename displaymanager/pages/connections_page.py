"""Connections: a guided "Connect a TV" helper in plain language."""
from __future__ import annotations

import logging

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea,
                               QVBoxLayout, QWidget)

from ..services import system_links
from ..state import AppState
from ..ui import icons
from ..utils.connection_doctor import Diagnosis, diagnose, pick_target, safe_mode
from ..utils.connection_kind import kind_of

log = logging.getLogger(__name__)

FIX_LABELS = {
    "duplicate": "Show same picture on TV",
    "extend": "Use TV as second screen",
    "only": "TV only",
    "safe": "Fix 'No signal'",
    "redetect": "Look for screens again",
    "cast": "Cast wirelessly",
    "sound": "Sound settings",
}
FIX_ICONS = {"duplicate": "duplicate", "extend": "extend", "only": "monitor", "safe": "hdmi",
             "redetect": "refresh", "cast": "wireless", "sound": "identify"}
_MODE_KINDS = {"duplicate", "extend", "only", "safe"}


def _is_ext(m) -> bool:
    return m.connected and kind_of(m.connection, m.device_name).is_external


def _mirror_labels(m) -> list[str]:
    seen: list[str] = []
    for c in m.mirrors:
        k = kind_of(c, "")
        if k.is_external and k.label not in seen:
            seen.append(k.label)
    return seen


def _is_ext_active(m) -> bool:
    return m.connected and m.active and (_is_ext(m) or bool(_mirror_labels(m)))


class ConnectionsPage(QWidget):
    modeRequested = Signal(str, str)      # kind ("duplicate"|"extend"|"only"|"safe"), device

    def __init__(self, state: AppState, parent=None) -> None:
        super().__init__(parent)
        self.state = state
        self.fix_buttons: dict[str, QPushButton] = {}
        self.rows: list[QWidget] = []
        self._newest: list[str] = []
        self._seen: set[str] = {m.device_name for m in state.monitors if _is_ext(m)}
        self._seeded = bool(state.monitors)
        self._target = ""
        self.diagnosis: Diagnosis | None = None

        title = QLabel("Connections")
        title.setObjectName("h1")
        hint = QLabel("Connect a TV or second screen. We'll tell you what to do next.")
        hint.setObjectName("muted")
        hint.setWordWrap(True)

        card = QFrame()
        card.setObjectName("card")
        self.status_title = QLabel()
        self.status_title.setObjectName("h2")
        self.status_title.setWordWrap(True)
        self.status_detail = QLabel()
        self.status_detail.setWordWrap(True)
        self.checklist_label = QLabel()
        self.checklist_label.setWordWrap(True)
        self.tip_label = QLabel()
        self.tip_label.setObjectName("muted")
        self.tip_label.setWordWrap(True)
        self.no_signal_btn = QPushButton("My TV says No signal")
        self.no_signal_btn.setCheckable(True)
        self.no_signal_btn.toggled.connect(lambda _=False: self.refresh_view())
        self._fix_row = QHBoxLayout()
        self._fix_row.setSpacing(8)
        clay = QVBoxLayout(card)
        clay.setContentsMargins(18, 16, 18, 16)
        clay.setSpacing(8)
        for w in (self.status_title, self.status_detail, self.checklist_label):
            clay.addWidget(w)
        clay.addLayout(self._fix_row)
        clay.addWidget(self.no_signal_btn)
        clay.addWidget(self.tip_label)

        screens = QLabel("Screens")
        screens.setObjectName("h2")
        self._rows_lay = QVBoxLayout()
        self._rows_lay.setSpacing(8)
        holder = QWidget()
        hl = QVBoxLayout(holder)
        hl.setContentsMargins(0, 0, 0, 0)
        hl.setSpacing(12)
        hl.addWidget(card)
        hl.addWidget(screens)
        hl.addLayout(self._rows_lay)
        hl.addStretch(1)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(holder)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 24, 28, 16)
        lay.setSpacing(12)
        lay.addWidget(title)
        lay.addWidget(hint)
        lay.addWidget(scroll, 1)

        state.monitorsChanged.connect(self.refresh_view)
        self.refresh_view()

    # ------------------------------------------------------------ view
    def clear_no_signal(self) -> None:
        self.no_signal_btn.blockSignals(True)
        self.no_signal_btn.setChecked(False)
        self.no_signal_btn.blockSignals(False)
        self.refresh_view()

    def refresh_view(self) -> None:
        mons = self.state.monitors
        if not self._seeded and mons:     # page built before the first detect: no banner
            self._seen = {m.device_name for m in mons if _is_ext(m)}
            self._seeded = True
        new = [m.device_name for m in mons if _is_ext(m) and m.device_name not in self._seen]
        for d in new:
            self._newest.append(d)
            self._seen.add(d)
        caps = self.state.service.capabilities
        checked = self.no_signal_btn.isChecked()
        safe_ok = self._safe_available(mons)
        diag = diagnose(mons, caps, checked, self._newest, safe_ok)
        if diag.target != self._target:
            self._target = diag.target
            if checked:
                self.no_signal_btn.blockSignals(True)
                self.no_signal_btn.setChecked(False)
                self.no_signal_btn.blockSignals(False)
                diag = diagnose(mons, caps, False, self._newest, safe_ok)
        self.diagnosis = diag

        title = diag.title
        if new:
            mon = next(m for m in mons if m.device_name == new[-1])
            title = f"New screen found: {kind_of(mon.connection, mon.device_name).label}. {title}"
        self.status_title.setText(title)
        self.status_detail.setText(diag.detail)
        self.checklist_label.setVisible(bool(diag.checklist))
        self.checklist_label.setText("\n".join(f"{i}. {t}" for i, t in enumerate(diag.checklist, 1)))
        self.tip_label.setVisible(bool(diag.tip))
        self.tip_label.setText(diag.tip)
        self.no_signal_btn.setVisible(any(_is_ext_active(m) for m in mons))

        self._rebuild_fixes(diag.fixes)
        self._rebuild_rows()

    def _safe_available(self, mons) -> bool:
        active = [m for m in mons if _is_ext_active(m)]
        target = pick_target(active, self._newest)
        if target is None:
            return True
        try:
            return safe_mode(self.state.service.supported_modes(target)) is not None
        except Exception:
            return False

    def _rebuild_fixes(self, fixes: list[str]) -> None:
        for b in self.fix_buttons.values():
            self._fix_row.removeWidget(b)
            b.deleteLater()
        self.fix_buttons = {}
        for key in fixes:
            b = QPushButton(FIX_LABELS[key])
            icons.set_button_icon(b, FIX_ICONS[key])
            b.clicked.connect(lambda _=False, k=key: self._run_fix(k))
            self._fix_row.addWidget(b)
            self.fix_buttons[key] = b

    def _rebuild_rows(self) -> None:
        for r in self.rows:
            self._rows_lay.removeWidget(r)
            r.deleteLater()
        self.rows = []
        for mon in self.state.monitors:
            kind = kind_of(mon.connection, mon.device_name)
            row = QFrame()
            row.setObjectName("card")
            ic = QLabel()
            ic.setPixmap(icons.pixmap(kind.icon, icons.color_for(kind.icon, self.state.theme.muted), 24))
            name = QLabel(f"Display {mon.number} - {mon.name}")
            same = _mirror_labels(mon)
            sub = QLabel(kind.label + (f" · Same picture on: {', '.join(same)}" if same else ""))
            sub.setObjectName("muted")
            if not mon.connected:
                status = "Unplugged"
            elif mon.active:
                status = f"On · {mon.width}x{mon.height}"
            else:
                status = "Plugged in, picture off"
            col = QVBoxLayout()
            col.setSpacing(0)
            col.addWidget(name)
            col.addWidget(sub)
            h = QHBoxLayout(row)
            h.addWidget(ic)
            h.addLayout(col, 1)
            h.addWidget(QLabel(status))
            self._rows_lay.addWidget(row)
            self.rows.append(row)

    # ------------------------------------------------------------ actions
    def _run_fix(self, key: str) -> None:
        target = self.diagnosis.target if self.diagnosis else ""
        if key in _MODE_KINDS:
            self.modeRequested.emit(key, target)
        elif key == "redetect":
            try:
                self.state.service.redetect()
                self.state.refresh(reset_pending=True)
            except Exception as exc:
                log.warning("Re-detect failed", exc_info=True)
                self.state.message.emit(f"Could not look for screens: {exc}")
        elif key == "cast":
            if not system_links.open_cast_settings():
                self.state.message.emit("Open your system's Cast settings.")
        elif key == "sound":
            if not system_links.open_sound_settings():
                self.state.message.emit("Open your system's Sound settings.")
