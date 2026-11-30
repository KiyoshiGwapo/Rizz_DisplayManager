"""Shared application state. Pages read from it and edit the *pending* layout;
nothing touches Windows until the user presses Apply."""
from __future__ import annotations

import logging
from dataclasses import replace

from PySide6.QtCore import QObject, Signal

from .models.display import Layout, Monitor, MonitorConfig, Orientation, VideoMode
from .services.display_service import DisplayService
from .services.errors import DisplayError
from .ui.theme import THEMES, Theme
from .utils.geometry import Rect, overlaps, snap_position
from .utils.settings import AppSettings

log = logging.getLogger(__name__)


class AppState(QObject):
    monitorsChanged = Signal()
    pendingChanged = Signal()
    selectionChanged = Signal(str)
    themeChanged = Signal()
    message = Signal(str)

    def __init__(self, service: DisplayService, settings: AppSettings) -> None:
        super().__init__()
        self.service = service
        self.settings = settings
        self.monitors: list[Monitor] = []
        self.baseline = Layout()
        self.pending = Layout()
        self.selected = ""
        self.busy = False          # True while applying / dragging: pauses auto-refresh
        self._known: dict[str, Monitor] = {}
        self._sig: tuple = ()
        self.theme_name = settings.theme

    # ---------------------------------------------------------------- theme
    @property
    def theme(self) -> Theme:
        return THEMES[self.theme_name]

    def toggle_theme(self) -> None:
        self.theme_name = "light" if self.theme_name == "dark" else "dark"
        self.settings.theme = self.theme_name
        self.themeChanged.emit()

    # ------------------------------------------------------------- queries
    def monitor(self, device: str) -> Monitor | None:
        return next((m for m in self.monitors if m.device_name == device), None)

    @property
    def connected(self) -> list[Monitor]:
        return [m for m in self.monitors if m.connected]

    @property
    def active(self) -> list[Monitor]:
        return [m for m in self.monitors if m.connected and m.active]

    @property
    def has_pending(self) -> bool:
        return self.pending != self.baseline

    @property
    def is_duplicate(self) -> bool:
        act = self.active
        return len(act) >= 2 and len({(m.x, m.y, m.width, m.height) for m in act}) == 1

    @property
    def mode_label(self) -> str:
        n_active = len(self.active)
        if n_active == 0:
            return "No active display"
        if n_active == 1:
            return "Single display" if len(self.connected) > 1 else "One display"
        return "Duplicate" if self.is_duplicate else "Extend"

    def modes_for(self, device: str) -> list[VideoMode]:
        mon = self.monitor(device)
        if not mon or not mon.connected or not mon.active:
            return []
        try:
            return self.service.supported_modes(mon)
        except Exception:
            log.warning("Could not read modes for %s", device, exc_info=True)
            return []

    # -------------------------------------------------------------- refresh
    def refresh(self, reset_pending: bool = False) -> None:
        if self.busy and not reset_pending:
            return
        try:
            current = self.service.detect()
        except Exception as exc:
            log.warning("Display detection failed", exc_info=True)
            self.message.emit(f"Could not read displays: {exc}")
            return
        try:
            self._apply_detected(current, reset_pending)
        except Exception as exc:     # runs from a 2.5 s timer: must never raise into Qt
            log.exception("Refreshing the display list failed")
            self.message.emit(f"Could not update the display list: {exc}")

    def _apply_detected(self, current: list[Monitor], reset_pending: bool) -> None:
        seen = {m.monitor_id for m in current}
        merged = list(current)
        for key, old in self._known.items():       # keep unplugged monitors visible
            if key not in seen:
                merged.append(replace(old, connected=False, active=False, primary=False))
        for m in current:
            self._known[m.monitor_id] = m
        merged.sort(key=lambda m: (not m.connected, m.number))

        sig = tuple(m.signature() for m in merged)
        if sig == self._sig and not reset_pending:
            return
        self._sig = sig
        self.monitors = merged

        new_base = Layout.from_monitors(merged)
        devices_changed = set(new_base.configs) != set(self.baseline.configs)
        if reset_pending or not self.has_pending or devices_changed:
            if self.has_pending and devices_changed and not reset_pending:
                self.message.emit("Displays changed; your unapplied edits were discarded.")
            self.pending = new_base.copy()
        self.baseline = new_base

        if not self.monitor(self.selected) or not self.monitor(self.selected).connected:
            first = next((m for m in merged if m.connected), None)
            self.selected = first.device_name if first else ""
            self.selectionChanged.emit(self.selected)
        self.monitorsChanged.emit()
        self.pendingChanged.emit()

    def select(self, device: str) -> None:
        if device != self.selected:
            self.selected = device
            self.selectionChanged.emit(device)

    # --------------------------------------------------------- pending edits
    def cfg(self, device: str) -> MonitorConfig | None:
        return self.pending.configs.get(device)

    def set_resolution(self, device: str, width: int, height: int) -> None:
        cfg = self.cfg(device)
        if not cfg:
            return
        rates = sorted({m.refresh for m in self.modes_for(device)
                        if (m.width, m.height) == (width, height)}, reverse=True)
        if rates and cfg.refresh not in rates:
            cfg.refresh = rates[0]
        if cfg.orientation.is_portrait:
            width, height = height, width
        cfg.width, cfg.height = width, height
        self._fix_overlaps(device)
        self.pendingChanged.emit()

    def set_refresh(self, device: str, refresh: int) -> None:
        cfg = self.cfg(device)
        if cfg:
            cfg.refresh = refresh
            self.pendingChanged.emit()

    def set_orientation(self, device: str, orientation: Orientation) -> None:
        cfg = self.cfg(device)
        if not cfg or cfg.orientation == orientation:
            return
        if cfg.orientation.is_portrait != orientation.is_portrait:
            cfg.width, cfg.height = cfg.height, cfg.width
        cfg.orientation = orientation
        self._fix_overlaps(device)
        self.pendingChanged.emit()

    def set_primary(self, device: str) -> None:
        if device in self.pending.configs and self.pending.primary != device:
            self.pending.primary = device
            self.pendingChanged.emit()

    def move_monitor(self, device: str, x: int, y: int) -> None:
        cfg = self.cfg(device)
        if cfg and (cfg.x, cfg.y) != (x, y):
            cfg.x, cfg.y = x, y
            self.pendingChanged.emit()

    def cancel_pending(self) -> None:
        self.pending = self.baseline.copy()
        self.pendingChanged.emit()

    def _fix_overlaps(self, changed: str) -> None:
        """After a size change, push any monitor now overlapping `changed` back to an edge."""
        cfgs = self.pending.configs
        me = cfgs[changed]
        me_rect = Rect(me.x, me.y, me.width, me.height)
        for dev, other in cfgs.items():
            if dev == changed or not other.enabled:
                continue
            if overlaps(me_rect, Rect(other.x, other.y, other.width, other.height)):
                rest = [Rect(c.x, c.y, c.width, c.height) for d, c in cfgs.items()
                        if d != dev and c.enabled]
                other.x, other.y = snap_position(other.x, other.y, other.width, other.height, rest)

    def describe_changes(self) -> list[str]:
        lines = []
        for dev, new in self.pending.configs.items():
            old = self.baseline.configs.get(dev)
            if not old:
                continue
            num = dev.split("DISPLAY")[-1]
            if (new.width, new.height) != (old.width, old.height):
                lines.append(f"Display {num}: {old.width}×{old.height} → {new.width}×{new.height}")
            if new.refresh != old.refresh:
                lines.append(f"Display {num}: {old.refresh} Hz → {new.refresh} Hz")
            if new.orientation != old.orientation:
                lines.append(f"Display {num}: {old.orientation.label} → {new.orientation.label}")
            if (new.x, new.y) != (old.x, old.y):
                lines.append(f"Display {num}: position changed")
        if self.pending.primary != self.baseline.primary:
            lines.append(f"Display {self.pending.primary.split('DISPLAY')[-1]} becomes the primary display")
        return lines


__all__ = ["AppState", "DisplayError"]
