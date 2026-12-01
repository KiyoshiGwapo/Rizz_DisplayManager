"""Wrappers over the DisplayConfig API (QueryDisplayConfig / SetDisplayConfig).

Used for: monitor model names + connection type, switching topology
(extend / duplicate) and snapshot / restore of the whole configuration.
"""
from __future__ import annotations

from dataclasses import dataclass

from ..errors import DisplayError
from . import native as n

_OUTPUT_TECH = {
    0: "VGA", 1: "S-Video", 2: "Composite", 3: "Component", 4: "DVI", 5: "HDMI",
    6: "LVDS", 8: "D-Jpn", 9: "SDI", 10: "DisplayPort", 11: "DisplayPort (embedded)",
    12: "UDI", 13: "UDI (embedded)", 14: "SDTV dongle", 15: "Miracast",
    16: "Wired (indirect)", 17: "Virtual (indirect)", 0x80000000: "Internal",
}

_SDC_ERRORS = {
    5: "Access denied by Windows.",
    31: "The display driver reported a general failure.",
    50: "This display configuration is not supported by the hardware.",
    87: "Windows rejected the requested display configuration.",
    1610: "Windows could not find a valid configuration for these displays.",
}


def describe_error(code: int) -> str:
    return _SDC_ERRORS.get(code, f"Windows returned error code {code}.")


@dataclass
class TargetInfo:
    friendly: str
    technology: str
    device_path: str


@dataclass
class ConfigSnapshot:
    """Opaque copy of the active DisplayConfig paths/modes."""
    paths: object
    n_paths: int
    modes: object
    n_modes: int


def _query(flags: int):
    for _ in range(6):
        np_, nm_ = n.UINT32(), n.UINT32()
        rc = n.user32.GetDisplayConfigBufferSizes(flags, n.byref(np_), n.byref(nm_))
        if rc:
            raise DisplayError(f"Could not read the display configuration. {describe_error(rc)}")
        paths = (n.PATH_INFO * np_.value)()
        modes = (n.MODE_INFO * nm_.value)()
        rc = n.user32.QueryDisplayConfig(flags, n.byref(np_), paths, n.byref(nm_), modes, None)
        if rc == n.ERROR_INSUFFICIENT_BUFFER:
            continue          # config changed between the two calls; retry
        if rc:
            raise DisplayError(f"Could not read the display configuration. {describe_error(rc)}")
        return paths, np_.value, modes, nm_.value
    raise DisplayError("The display configuration kept changing while it was being read.")


def _target_name(path) -> TargetInfo | None:
    req = n.TARGET_DEVICE_NAME()
    req.header.type = n.DISPLAYCONFIG_DEVICE_INFO_GET_TARGET_NAME
    req.header.size = n.sizeof(req)
    req.header.adapterId = path.targetInfo.adapterId
    req.header.id = path.targetInfo.id
    if n.user32.DisplayConfigGetDeviceInfo(n.byref(req)) != 0:
        return None
    tech = _OUTPUT_TECH.get(path.targetInfo.outputTechnology, "")
    return TargetInfo(req.monitorFriendlyDeviceName.strip(), tech, req.monitorDevicePath)


def _source_gdi_name(path) -> str:
    req = n.SOURCE_DEVICE_NAME()
    req.header.type = n.DISPLAYCONFIG_DEVICE_INFO_GET_SOURCE_NAME
    req.header.size = n.sizeof(req)
    req.header.adapterId = path.sourceInfo.adapterId
    req.header.id = path.sourceInfo.id
    if n.user32.DisplayConfigGetDeviceInfo(n.byref(req)) != 0:
        return ""
    return req.viewGdiDeviceName


def query_target_names() -> tuple[dict[str, TargetInfo], dict[str, TargetInfo]]:
    """Returns (by_device_path_lowercase, by_gdi_name_lowercase)."""
    by_path: dict[str, TargetInfo] = {}
    by_gdi: dict[str, TargetInfo] = {}
    paths, np_, _modes, _nm = _query(n.QDC_ALL_PATHS)
    active_paths, na, _m, _nm2 = _query(n.QDC_ONLY_ACTIVE_PATHS)
    for i in range(np_):
        if not paths[i].targetInfo.targetAvailable:
            continue
        info = _target_name(paths[i])
        if info and info.device_path:
            by_path.setdefault(info.device_path.lower(), info)
    for i in range(na):
        info = _target_name(active_paths[i])
        gdi = _source_gdi_name(active_paths[i])
        if info and gdi:
            by_gdi[gdi.lower()] = info
    return by_path, by_gdi


def capture_active() -> ConfigSnapshot:
    paths, np_, modes, nm_ = _query(n.QDC_ONLY_ACTIVE_PATHS)
    return ConfigSnapshot(paths, np_, modes, nm_)


def restore(snapshot: ConfigSnapshot) -> None:
    flags = (n.SDC_APPLY | n.SDC_USE_SUPPLIED_DISPLAY_CONFIG
             | n.SDC_SAVE_TO_DATABASE | n.SDC_ALLOW_CHANGES)
    rc = n.user32.SetDisplayConfig(snapshot.n_paths, snapshot.paths,
                                   snapshot.n_modes, snapshot.modes, flags)
    if rc:
        raise DisplayError(f"Could not restore the previous display configuration. {describe_error(rc)}")


def set_topology(kind: str) -> None:
    flag = {"extend": n.SDC_TOPOLOGY_EXTEND, "clone": n.SDC_TOPOLOGY_CLONE}[kind]
    rc = n.user32.SetDisplayConfig(0, None, 0, None, flag | n.SDC_APPLY)
    if rc:
        raise DisplayError(f"Could not switch display mode. {describe_error(rc)}")


def force_redetect() -> None:
    """Ask Windows to re-enumerate outputs and modes, keeping the current configuration."""
    flags = n.SDC_APPLY | n.SDC_USE_DATABASE_CURRENT | n.SDC_FORCE_MODE_ENUMERATION
    rc = n.user32.SetDisplayConfig(0, None, 0, None, flags)
    if rc:
        raise DisplayError(f"Could not re-detect displays. {describe_error(rc)}")
