"""Plain data models. No Windows or Qt code lives here."""
from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from enum import IntEnum


class Orientation(IntEnum):
    """Values match the Windows DMDO_* constants."""
    LANDSCAPE = 0
    PORTRAIT = 1
    LANDSCAPE_FLIPPED = 2
    PORTRAIT_FLIPPED = 3

    @property
    def is_portrait(self) -> bool:
        return self in (Orientation.PORTRAIT, Orientation.PORTRAIT_FLIPPED)

    @property
    def label(self) -> str:
        return {0: "Landscape", 1: "Portrait", 2: "Landscape (flipped)",
                3: "Portrait (flipped)"}[int(self)]


@dataclass(frozen=True)
class VideoMode:
    """A mode a monitor supports, always stored in unrotated (landscape) form."""
    width: int
    height: int
    refresh: int


@dataclass
class Monitor:
    """A monitor as reported by Windows right now (or last seen, if disconnected)."""
    device_name: str            # e.g. \\.\DISPLAY2  (GDI name)
    monitor_id: str             # stable id (device interface path when known)
    name: str                   # friendly model name
    connection: str = ""        # HDMI / DisplayPort / ...
    adapter: str = ""
    connected: bool = True      # physically present
    active: bool = True         # part of the desktop
    primary: bool = False
    x: int = 0
    y: int = 0
    width: int = 0              # effective (rotated) size
    height: int = 0
    refresh: int = 0
    orientation: Orientation = Orientation.LANDSCAPE
    mirrors: tuple[str, ...] = ()   # connection technology of other screens showing the same picture

    @property
    def number(self) -> int:
        m = re.search(r"(\d+)$", self.device_name)
        return int(m.group(1)) if m else 0

    @property
    def native_size(self) -> tuple[int, int]:
        """Resolution in unrotated form (what the resolution list shows)."""
        if self.orientation.is_portrait:
            return self.height, self.width
        return self.width, self.height

    @property
    def status(self) -> str:
        if not self.connected:
            return "Disconnected"
        return "Active" if self.active else "Inactive"

    def signature(self) -> tuple:
        return (self.device_name, self.monitor_id, self.name, self.connection,
                self.connected, self.active, self.primary, self.x, self.y,
                self.width, self.height, self.refresh, int(self.orientation),
                self.mirrors)


@dataclass
class MonitorConfig:
    """Desired state of one monitor (what the UI edits and Apply sends)."""
    device_name: str
    enabled: bool
    x: int
    y: int
    width: int                  # effective (rotated) size
    height: int
    refresh: int
    orientation: Orientation = Orientation.LANDSCAPE

    @property
    def native_size(self) -> tuple[int, int]:
        if self.orientation.is_portrait:
            return self.height, self.width
        return self.width, self.height


@dataclass
class Layout:
    """Desired configuration of all active monitors."""
    configs: dict[str, MonitorConfig] = field(default_factory=dict)
    primary: str = ""

    @classmethod
    def from_monitors(cls, monitors: list[Monitor]) -> "Layout":
        layout = cls()
        for m in monitors:
            if m.connected and m.active:
                layout.configs[m.device_name] = MonitorConfig(
                    m.device_name, True, m.x, m.y, m.width, m.height,
                    m.refresh, m.orientation)
                if m.primary:
                    layout.primary = m.device_name
        if not layout.primary and layout.configs:
            layout.primary = next(iter(layout.configs))
        return layout

    def copy(self) -> "Layout":
        return Layout({k: replace(v) for k, v in self.configs.items()}, self.primary)


@dataclass(frozen=True)
class Capabilities:
    """What the current platform/session can do. `reason` explains any False flag."""
    can_apply: bool = True
    can_capture: bool = True
    can_control: bool = True
    reason: str = ""
