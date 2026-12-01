"""Linux display backend: xrandr on X11, read-only /sys/class/drm elsewhere.

Every public method either succeeds or raises DisplayError with a message
that is safe to show to the user.
"""
from __future__ import annotations

import logging
import os
import re
import subprocess
from pathlib import Path

from ...models.display import (Capabilities, Layout, Monitor, MonitorConfig, Orientation,
                               VideoMode)
from ..display_service import DisplayService, Snapshot
from ..errors import DisplayError
from . import sysfs, xrandr
from .session import detect_session
from .xrandr import XOutput

log = logging.getLogger(__name__)

WAYLAND_REASON = ("Your Linux desktop (Wayland) doesn't let apps change screens. "
                  "Use your system's Display settings, or log in with an X11 session.")
NO_XLIB_REASON = "Install python-xlib to control screens from the app."
_TIMEOUT = 10


def _norm(name: str) -> str:
    return re.sub(r"-A-", "-", name)


class LinuxDisplayService(DisplayService):
    def __init__(self, session: str | None = None, runner=subprocess.run,
                 sysfs_root: Path = Path("/sys/class/drm")) -> None:
        super().__init__()
        self._session = session if session is not None else detect_session(os.environ)
        self._run = runner
        self._sysfs_root = Path(sysfs_root)
        self._outputs: list[XOutput] = []

    # --------------------------------------------------------- capabilities
    @property
    def _x11(self) -> bool:
        return self._session == "x11"

    @property
    def capabilities(self) -> Capabilities:
        if not self._x11:
            return Capabilities(False, False, False, WAYLAND_REASON)
        try:
            import Xlib  # noqa: F401
        except ImportError:
            return Capabilities(True, True, False, NO_XLIB_REASON)
        return Capabilities(True, True, True, "")

    def _require_apply(self) -> None:
        if not self.capabilities.can_apply:
            raise DisplayError(WAYLAND_REASON)

    # -------------------------------------------------------------- xrandr
    def _xrandr(self, args: list[str], what: str) -> subprocess.CompletedProcess:
        try:
            proc = self._run(args, capture_output=True, text=True, timeout=_TIMEOUT)
        except (FileNotFoundError, subprocess.TimeoutExpired, OSError) as exc:
            raise DisplayError(f"{what}: {exc}" if what else f"xrandr failed: {exc}") from exc
        if proc.returncode != 0:
            detail = (proc.stderr or "").strip() or "xrandr failed"
            raise DisplayError(f"{what}: {detail}" if what else detail)
        return proc

    def _query(self, probe: bool = False) -> list[XOutput]:
        # --current reads the cached state; --query re-probes connectors (flicker, DDC traffic).
        cmd = ["xrandr", "--query" if probe else "--current"]
        proc = self._xrandr(cmd, "Could not read displays from xrandr")
        self._outputs = xrandr.parse_query(proc.stdout or "")
        return self._outputs

    # ----------------------------------------------------------- detection
    def detect(self) -> list[Monitor]:
        if not self._x11:
            return self._detect_sysfs()
        models = {_norm(c.name): c.model for c in sysfs.read_connectors(self._sysfs_root)
                  if c.model}
        mons: list[Monitor] = []
        for o in self._query():
            if not o.connected:
                continue
            mons.append(Monitor(
                device_name=o.name, monitor_id=o.name,
                name=models.get(_norm(o.name)) or o.name, connection="",
                connected=True, active=o.active, primary=o.primary and o.active,
                x=o.x, y=o.y, width=o.width, height=o.height, refresh=o.refresh,
                orientation=_orientation(o.rotation)))
        alive = {m.device_name for m in mons}
        for stale in set(self._modes_cache) - alive:
            del self._modes_cache[stale]
        return mons

    def _detect_sysfs(self) -> list[Monitor]:
        mons: list[Monitor] = []
        x = 0
        for c in sysfs.read_connectors(self._sysfs_root):
            if not c.connected:
                continue
            w, h = c.modes[0] if c.modes else (0, 0)
            mons.append(Monitor(
                device_name=c.name, monitor_id=c.name, name=c.model or c.name,
                connected=True, active=bool(c.modes), primary=not mons,
                x=x, y=0, width=w, height=h, refresh=60 if c.modes else 0))
            x += w
        return mons

    def supported_modes(self, monitor: Monitor) -> list[VideoMode]:
        cached = self._modes_cache.get(monitor.device_name)
        if cached is not None:
            return cached
        if self._x11 and not any(o.name == monitor.device_name for o in self._outputs):
            self._query()
        out = next((o for o in self._outputs if o.name == monitor.device_name), None)
        if out is None:
            return []
        result = sorted({VideoMode(w, h, r) for w, h, r in out.modes},
                        key=lambda m: (-m.width * m.height, -m.width, -m.refresh))
        if result:
            self._modes_cache[monitor.device_name] = result
        return result

    # ----------------------------------------------------- snapshot/restore
    def snapshot(self) -> Snapshot:
        layout = Layout.from_monitors(self.detect())
        if not layout.configs:
            raise DisplayError("No active displays were found.")
        return Snapshot(None, layout)

    def restore(self, snap: Snapshot) -> None:
        if not self.capabilities.can_apply:
            return      # nothing could have changed; don't raise a second error
        layout = snap.layout.copy()
        connected = {o.name for o in self._query() if o.connected}
        for name in [n for n in layout.configs if n not in connected]:
            del layout.configs[name]     # unplugged since the snapshot
        if not layout.configs:
            raise DisplayError("None of the previous screens are connected any more.")
        if layout.primary not in layout.configs:
            layout.primary = next(iter(layout.configs))
        self._apply(layout)

    # ---------------------------------------------------------- operations
    def _apply(self, layout: Layout) -> None:
        self._require_apply()
        outputs = self._query()
        self._xrandr(xrandr.build_apply_args(layout, outputs), "")
        self._modes_cache.clear()

    def redetect(self) -> None:
        if not self._x11:
            return
        try:
            self._query(probe=True)
        except DisplayError:
            log.warning("xrandr re-detection failed", exc_info=True)

    def set_extend(self) -> None:
        self._require_apply()
        connected = sorted((o for o in self._query() if o.connected),
                           key=lambda o: (not o.primary, _number(o.name), o.name.lower()))
        if not connected:
            raise DisplayError("No displays are connected.")
        primary = next((o.name for o in connected if o.primary), connected[0].name)
        layout = Layout(primary=primary)
        x = 0
        for o in connected:
            w, h, r = o.preferred or (o.modes[0] if o.modes else (o.width, o.height, o.refresh))
            if not w or not h:
                continue
            layout.configs[o.name] = MonitorConfig(o.name, True, x, 0, w, h, r or 60)
            x += w
        if not layout.configs:
            raise DisplayError("No usable display modes were found.")
        if primary not in layout.configs:
            layout.primary = next(iter(layout.configs))
        self._xrandr(xrandr.build_apply_args(layout, self._outputs), "")
        self._modes_cache.clear()

    def set_duplicate(self) -> None:
        self._require_apply()
        connected = [o for o in self._query() if o.connected]
        if not connected:
            raise DisplayError("No displays are connected.")
        sizes = [{(w, h) for w, h, _ in o.modes} for o in connected]
        common = set.intersection(*sizes)
        if not common:
            first = connected[0].name
            args = ["xrandr", "--output", first, "--auto"]
            for o in connected[1:]:
                args += ["--output", o.name, "--auto", "--same-as", first]
            self._xrandr(args, "")
            self._modes_cache.clear()
            return
        w, h = max(common, key=lambda s: (s[0] * s[1], s[0]))
        rates = [{r for mw, mh, r in o.modes if (mw, mh) == (w, h)} for o in connected]
        shared = set.intersection(*rates)
        primary = next((o.name for o in connected if o.primary), connected[0].name)
        layout = Layout(primary=primary)
        for o, rs in zip(connected, rates):
            layout.configs[o.name] = MonitorConfig(
                o.name, True, 0, 0, w, h, max(shared) if shared else max(rs))
        self._xrandr(xrandr.build_apply_args(layout, self._outputs), "")
        self._modes_cache.clear()


def _number(name: str) -> int:
    m = re.search(r"(\d+)$", name)
    return int(m.group(1)) if m else 0


def _orientation(rotation: str) -> Orientation:
    return {"left": Orientation.PORTRAIT, "inverted": Orientation.LANDSCAPE_FLIPPED,
            "right": Orientation.PORTRAIT_FLIPPED}.get(rotation, Orientation.LANDSCAPE)
