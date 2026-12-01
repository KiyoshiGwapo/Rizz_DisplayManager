"""Thin wrappers over EnumDisplayDevices / EnumDisplaySettings / ChangeDisplaySettingsEx."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from . import native as n

_MAX_OUTPUTS = 64
_MAX_MODES = 8192


@dataclass
class AdapterOutput:
    device_name: str            # \\.\DISPLAY1
    adapter: str                # GPU name
    attached: bool              # part of the desktop
    primary: bool
    has_monitor: bool           # a monitor is plugged into this output
    monitor_string: str         # e.g. "Generic PnP Monitor"
    monitor_path: str           # device interface path ("" if unknown)
    mirror_paths: list[str] = field(default_factory=list)   # other active screens on this source (Duplicate)


def enum_outputs() -> list[AdapterOutput]:
    outputs: list[AdapterOutput] = []
    i = 0
    while i < _MAX_OUTPUTS:      # hard cap: a misbehaving driver must not hang the app
        dd = n.DISPLAY_DEVICEW()
        dd.cb = n.sizeof(dd)
        if not n.user32.EnumDisplayDevicesW(None, i, n.byref(dd), 0):
            break
        i += 1
        if dd.StateFlags & n.DISPLAY_DEVICE_MIRRORING_DRIVER:
            continue
        child = n.DISPLAY_DEVICEW()
        child.cb = n.sizeof(child)
        has_monitor = bool(n.user32.EnumDisplayDevicesW(
            dd.DeviceName, 0, n.byref(child), n.EDD_GET_DEVICE_INTERFACE_NAME))
        mirrors: list[str] = []
        if has_monitor:
            j = 1
            while j < _MAX_OUTPUTS:   # same hard cap as above
                c = n.DISPLAY_DEVICEW()
                c.cb = n.sizeof(c)
                if not n.user32.EnumDisplayDevicesW(
                        dd.DeviceName, j, n.byref(c), n.EDD_GET_DEVICE_INTERFACE_NAME):
                    break
                j += 1
                if c.StateFlags & n.DISPLAY_DEVICE_ACTIVE:
                    mirrors.append(c.DeviceID)
        outputs.append(AdapterOutput(
            device_name=dd.DeviceName,
            adapter=dd.DeviceString,
            attached=bool(dd.StateFlags & n.DISPLAY_DEVICE_ATTACHED_TO_DESKTOP),
            primary=bool(dd.StateFlags & n.DISPLAY_DEVICE_PRIMARY_DEVICE),
            has_monitor=has_monitor,
            monitor_string=child.DeviceString if has_monitor else "",
            monitor_path=child.DeviceID if has_monitor else "",
            mirror_paths=mirrors,
        ))
    return outputs


def current_mode(device_name: str) -> Optional[n.DEVMODEW]:
    dm = n.DEVMODEW()
    dm.dmSize = n.sizeof(dm)
    if n.user32.EnumDisplaySettingsExW(device_name, n.ENUM_CURRENT_SETTINGS, n.byref(dm), 0):
        return dm
    return None


def list_modes(device_name: str) -> list[tuple[int, int, int, int]]:
    """Raw supported modes as (width, height, refresh, bits) in the CURRENT orientation."""
    modes = []
    i = 0
    while i < _MAX_MODES:
        dm = n.DEVMODEW()
        dm.dmSize = n.sizeof(dm)
        if not n.user32.EnumDisplaySettingsExW(device_name, i, n.byref(dm), 0):
            break
        i += 1
        modes.append((dm.dmPelsWidth, dm.dmPelsHeight, dm.dmDisplayFrequency, dm.dmBitsPerPel))
    return modes


def make_devmode(width: int, height: int, refresh: int = 0, orientation: int = 0,
                 x: Optional[int] = None, y: Optional[int] = None) -> n.DEVMODEW:
    dm = n.DEVMODEW()
    dm.dmSize = n.sizeof(dm)
    dm.dmPelsWidth = width
    dm.dmPelsHeight = height
    fields = n.DM_PELSWIDTH | n.DM_PELSHEIGHT
    if width and height:
        dm.dmBitsPerPel = 32
        fields |= n.DM_BITSPERPEL
        dm.dmDisplayOrientation = int(orientation)
        fields |= n.DM_DISPLAYORIENTATION
        if refresh:
            dm.dmDisplayFrequency = refresh
            fields |= n.DM_DISPLAYFREQUENCY
    if x is not None and y is not None:
        dm.dmPosition.x = x
        dm.dmPosition.y = y
        fields |= n.DM_POSITION
    dm.dmFields = fields
    return dm


def change(device_name: str, devmode: n.DEVMODEW, flags: int) -> int:
    return n.user32.ChangeDisplaySettingsExW(device_name, n.byref(devmode), None, flags, None)


def commit() -> int:
    """Apply everything staged with CDS_NORESET."""
    return n.user32.ChangeDisplaySettingsExW(None, None, None, 0, None)


_CDS_MESSAGES = {
    n.DISP_CHANGE_RESTART: "Windows needs a restart for this change to take effect.",
    n.DISP_CHANGE_FAILED: "The display driver failed to apply the settings.",
    n.DISP_CHANGE_BADMODE: "That resolution or refresh rate is not supported by this display.",
    n.DISP_CHANGE_NOTUPDATED: "Windows could not save the settings to the registry.",
    n.DISP_CHANGE_BADFLAGS: "Windows rejected the request (invalid flags).",
    n.DISP_CHANGE_BADPARAM: "Windows rejected the request (invalid parameter).",
    n.DISP_CHANGE_BADDUALVIEW: "The settings are not valid while in dual-view (duplicate) mode.",
}


def describe_result(code: int) -> str:
    return _CDS_MESSAGES.get(code, f"Windows returned error code {code}.")
