"""Platform-neutral display service: abstract base, validation and the factory.

Backends live in `services/windows/backend.py` (and, later, `services/linux/`).
Every public method either succeeds or raises DisplayError with a message
that is safe to show to the user.
"""
from __future__ import annotations

import logging
import sys
from abc import ABC, abstractmethod
from dataclasses import dataclass

from ..models.display import Capabilities, Layout, Monitor, MonitorConfig, VideoMode
from .errors import DisplayError

log = logging.getLogger(__name__)


@dataclass
class Snapshot:
    """Everything needed to put the displays back the way they were."""
    config: object | None      # backend-specific; opaque to everything else
    layout: Layout


class DisplayService(ABC):
    def __init__(self) -> None:
        self._modes_cache: dict[str, list[VideoMode]] = {}

    @property
    def capabilities(self) -> Capabilities:
        return Capabilities()

    @abstractmethod
    def detect(self) -> list[Monitor]: ...

    @abstractmethod
    def supported_modes(self, monitor: Monitor) -> list[VideoMode]: ...

    @abstractmethod
    def snapshot(self) -> Snapshot: ...

    @abstractmethod
    def restore(self, snap: Snapshot) -> None: ...

    @abstractmethod
    def set_extend(self) -> None: ...

    @abstractmethod
    def set_duplicate(self) -> None: ...

    @abstractmethod
    def redetect(self) -> None:
        """Ask the OS to re-scan outputs (e.g. after a cable is plugged in)."""

    @abstractmethod
    def _apply(self, layout: Layout) -> None:
        """Backend-specific apply; called after `apply_layout` validated the layout."""

    def show_only(self, device_name: str) -> None:
        """Keep only one display on; every other display is turned off."""
        mons = [m for m in self.detect() if m.connected]
        target = next((m for m in mons if m.device_name == device_name), None)
        if target is None:
            raise DisplayError("That display is not connected.")
        if not target.active:
            self.set_extend()                       # wake it up first
            mons = [m for m in self.detect() if m.connected]
            target = next((m for m in mons if m.device_name == device_name), None)
            if target is None or not target.active:
                raise DisplayError("The display could not be turned on.")
        layout = Layout(primary=target.device_name)
        for m in mons:
            if m.active:
                layout.configs[m.device_name] = MonitorConfig(
                    m.device_name, m is target, 0, 0, m.width, m.height, m.refresh, m.orientation)
        self.apply_layout(layout)

    def set_safe_mode(self, device_name: str) -> None:
        """Set one display to a picture size most TVs accept (see `safe_mode`)."""
        from ..utils.connection_doctor import safe_mode

        mons = self.detect()
        mon = next((m for m in mons if m.device_name == device_name and m.connected), None)
        if mon is None or not mon.active:
            raise DisplayError("That display is not on.")
        mode = safe_mode(self.supported_modes(mon))
        if mode is None:
            raise DisplayError("No picture size that TVs usually accept was found.")
        layout = Layout.from_monitors(mons)
        w, h = (mode.height, mode.width) if mon.orientation.is_portrait else (mode.width, mode.height)
        cfg = layout.configs[device_name]
        cfg.width, cfg.height, cfg.refresh = w, h, mode.refresh
        self.apply_layout(layout)

    def apply_layout(self, layout: Layout) -> None:
        """Validate, then apply resolution / refresh / orientation / position / primary / on-off."""
        enabled = [c for c in layout.configs.values() if c.enabled]
        if not enabled:
            raise DisplayError("At least one display must stay on.")
        if layout.primary not in {c.device_name for c in enabled}:
            raise DisplayError("The primary display must be one of the displays that stay on.")

        live = {m.device_name: m for m in self.detect() if m.connected}
        for cfg in layout.configs.values():
            if cfg.device_name not in live:
                raise DisplayError(f"Display {_num(cfg.device_name)} is no longer connected.")
        self._apply(layout)


def _num(device_name: str) -> str:
    """Display number for messages: the digits of the device name, else the name."""
    digits = "".join(ch for ch in device_name if ch.isdigit())
    return digits or device_name


def create_display_service() -> DisplayService:
    """Pick the backend for this OS. Imports lazily so no platform module loads on the other OS."""
    if sys.platform == "win32":
        from .windows.backend import WindowsDisplayService
        return WindowsDisplayService()
    if sys.platform.startswith("linux"):
        from .linux.backend import LinuxDisplayService
        return LinuxDisplayService()
    raise DisplayError("This system is not supported yet.")
