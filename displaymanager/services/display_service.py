"""High level display operations. The only module the UI talks to for Windows.

Every public method either succeeds or raises DisplayError with a message
that is safe to show to the user.
"""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass

from ..models.display import Layout, Monitor, MonitorConfig, Orientation, VideoMode
from .errors import DisplayError
from .windows import displayconfig, gdi
from .windows import native as n

log = logging.getLogger(__name__)


@dataclass
class Snapshot:
    """Everything needed to put the displays back the way they were."""
    config: displayconfig.ConfigSnapshot | None
    layout: Layout


class DisplayService:
    def __init__(self) -> None:
        self._modes_cache: dict[str, list[VideoMode]] = {}

    # ------------------------------------------------------------ detection
    def detect(self) -> list[Monitor]:
        """Return every monitor Windows currently knows about (active or not)."""
        try:
            by_path, by_gdi = displayconfig.query_target_names()
        except Exception:
            log.warning("Monitor names unavailable", exc_info=True)
            by_path, by_gdi = {}, {}   # names are cosmetic; never fail detection over them

        monitors: list[Monitor] = []
        try:
            outputs = gdi.enum_outputs()
        except Exception as exc:
            raise DisplayError(f"Could not enumerate displays: {exc}") from exc

        for out in outputs:
            try:
                dm = gdi.current_mode(out.device_name) if out.attached else None
            except Exception:
                log.warning("Could not read the mode of %s", out.device_name, exc_info=True)
                dm = None
            active = dm is not None and dm.dmPelsWidth > 0 and dm.dmPelsHeight > 0
            if not active and not out.has_monitor:
                continue   # empty output, nothing plugged in
            info = by_path.get(out.monitor_path.lower()) or by_gdi.get(out.device_name.lower())
            name = (info.friendly if info and info.friendly else "") or out.monitor_string or "Generic monitor"
            mon = Monitor(
                device_name=out.device_name,
                monitor_id=out.monitor_path or out.device_name,
                name=name,
                connection=info.technology if info else "",
                adapter=out.adapter,
                connected=True,
                active=active,
                primary=out.primary and active,
            )
            if active:
                mon.x, mon.y = dm.dmPosition.x, dm.dmPosition.y
                mon.width, mon.height = dm.dmPelsWidth, dm.dmPelsHeight
                mon.refresh = dm.dmDisplayFrequency
                mon.orientation = Orientation(dm.dmDisplayOrientation & 3)
            monitors.append(mon)
        monitors.sort(key=lambda m: m.number)
        alive = {m.device_name for m in monitors}
        for stale in set(self._modes_cache) - alive:
            del self._modes_cache[stale]
        return monitors

    def supported_modes(self, monitor: Monitor) -> list[VideoMode]:
        """Modes the hardware reports as supported, normalised to landscape."""
        cached = self._modes_cache.get(monitor.device_name)
        if cached is not None:
            return cached
        try:
            raw = gdi.list_modes(monitor.device_name)
        except Exception as exc:
            log.exception("Listing modes failed for %s", monitor.device_name)
            raise DisplayError(f"Could not read the supported modes: {exc}") from exc
        swap = monitor.orientation.is_portrait
        picked = [r for r in raw if r[3] == 32 and r[2] > 1] or [r for r in raw if r[2] > 1]
        modes = {VideoMode(h, w, hz) if swap else VideoMode(w, h, hz) for w, h, hz, _ in picked}
        result = sorted(modes, key=lambda m: (-m.width * m.height, -m.width, -m.refresh))
        if result:
            self._modes_cache[monitor.device_name] = result
        return result

    # ------------------------------------------------------ snapshot/restore
    def snapshot(self) -> Snapshot:
        try:
            config = displayconfig.capture_active()
        except Exception:
            log.warning("Could not capture the DisplayConfig snapshot", exc_info=True)
            config = None   # still have the GDI-level layout as a fallback
        layout = Layout.from_monitors(self.detect())
        if not layout.configs:
            raise DisplayError("No active displays were found.")
        return Snapshot(config, layout)

    def restore(self, snap: Snapshot) -> None:
        """Put the displays back. Tries DisplayConfig first, then GDI."""
        first_error: Exception | None = None
        if snap.config is not None:
            try:
                displayconfig.restore(snap.config)
                time.sleep(0.5)
                return
            except Exception as exc:
                log.warning("DisplayConfig restore failed; falling back to GDI", exc_info=True)
                first_error = exc
        layout = snap.layout.copy()
        try:
            current = self.detect()
        except DisplayError as exc:
            raise DisplayError(
                f"Could not restore the previous display layout: {exc}\n"
                "Press Win+P to pick a display mode, or reconnect your monitors.") from first_error or exc
        for mon in current:            # anything now active but not before gets detached
            if mon.active and mon.device_name not in layout.configs:
                layout.configs[mon.device_name] = MonitorConfig(
                    mon.device_name, False, 0, 0, mon.width, mon.height, mon.refresh, mon.orientation)
        try:
            self.apply_layout(layout)
        except Exception as exc:
            log.exception("GDI restore failed")
            raise DisplayError(
                f"Could not restore the previous display layout: {exc}\n"
                "Press Win+P to pick a display mode, or reconnect your monitors.") from first_error or exc

    # ----------------------------------------------------------- operations
    def set_extend(self) -> None:
        displayconfig.set_topology("extend")
        time.sleep(0.7)

    def set_duplicate(self) -> None:
        displayconfig.set_topology("clone")
        time.sleep(0.7)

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
                raise DisplayError("Windows could not turn that display on.")
        layout = Layout(primary=target.device_name)
        for m in mons:
            if m.active:
                layout.configs[m.device_name] = MonitorConfig(
                    m.device_name, m is target, 0, 0, m.width, m.height, m.refresh, m.orientation)
        self.apply_layout(layout)

    def apply_layout(self, layout: Layout) -> None:
        """Apply resolution / refresh / orientation / position / primary / on-off."""
        enabled = [c for c in layout.configs.values() if c.enabled]
        if not enabled:
            raise DisplayError("At least one display must stay on.")
        if layout.primary not in {c.device_name for c in enabled}:
            raise DisplayError("The primary display must be one of the displays that stay on.")

        live = {m.device_name: m for m in self.detect() if m.connected}
        for cfg in layout.configs.values():
            if cfg.device_name not in live:
                raise DisplayError(f"Display {_num(cfg.device_name)} is no longer connected.")

        # 1. Dry-run each mode so unsupported combos fail before anything changes.
        for cfg in enabled:
            test = gdi.make_devmode(cfg.width, cfg.height, cfg.refresh, cfg.orientation)
            rc = gdi.change(cfg.device_name, test, n.CDS_TEST)
            if rc != n.DISP_CHANGE_SUCCESSFUL:
                raise DisplayError(
                    f"Display {_num(cfg.device_name)} can't use {cfg.width} × {cfg.height} "
                    f"at {cfg.refresh} Hz ({gdi.describe_result(rc)})")

        # 2. Stage every change. Windows requires the primary display at (0, 0),
        #    so shift the whole arrangement to put it there.
        origin = layout.configs[layout.primary]
        ox, oy = origin.x, origin.y
        ordered = sorted(layout.configs.values(), key=lambda c: c.device_name != layout.primary)
        for cfg in ordered:
            x, y = cfg.x - ox, cfg.y - oy
            if cfg.enabled:
                dm = gdi.make_devmode(cfg.width, cfg.height, cfg.refresh, cfg.orientation, x, y)
            else:
                dm = gdi.make_devmode(0, 0, x=x, y=y)      # 0×0 detaches the display
            flags = n.CDS_UPDATEREGISTRY | n.CDS_NORESET
            if cfg.device_name == layout.primary:
                flags |= n.CDS_SET_PRIMARY
            rc = gdi.change(cfg.device_name, dm, flags)
            if rc != n.DISP_CHANGE_SUCCESSFUL:
                raise DisplayError(
                    f"Display {_num(cfg.device_name)}: {gdi.describe_result(rc)}")

        # 3. Commit everything at once.
        rc = gdi.commit()
        if rc not in (n.DISP_CHANGE_SUCCESSFUL, n.DISP_CHANGE_RESTART):
            raise DisplayError(gdi.describe_result(rc))
        time.sleep(0.7)


def _num(device_name: str) -> str:
    digits = "".join(ch for ch in device_name if ch.isdigit())
    return digits or device_name
