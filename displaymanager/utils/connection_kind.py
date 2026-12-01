"""Work out what kind of cable/link a screen uses. Pure: no Qt, no OS calls."""
from __future__ import annotations

import re
from enum import Enum


class ConnKind(Enum):
    HDMI = "HDMI"
    DISPLAYPORT = "DisplayPort / USB-C"
    USB_ADAPTER = "USB display adapter"
    WIRELESS = "Wireless"
    BUILT_IN = "Built-in screen"
    VGA = "VGA"
    DVI = "DVI"
    VIRTUAL = "Virtual screen"
    OTHER = "Other"
    UNKNOWN = "Unknown"

    @property
    def label(self) -> str:
        return self.value

    @property
    def icon(self) -> str:
        return {
            ConnKind.HDMI: "hdmi",
            ConnKind.USB_ADAPTER: "usb",
            ConnKind.WIRELESS: "wireless",
            ConnKind.BUILT_IN: "laptop",
        }.get(self, "monitor")

    @property
    def is_external(self) -> bool:
        return self in _EXTERNAL


_EXTERNAL = {ConnKind.HDMI, ConnKind.DISPLAYPORT, ConnKind.USB_ADAPTER,
             ConnKind.WIRELESS, ConnKind.VGA, ConnKind.DVI, ConnKind.OTHER}

# Exact strings produced by services/windows/displayconfig.py (_OUTPUT_TECH).
_WINDOWS = {
    "HDMI": ConnKind.HDMI,
    "DisplayPort": ConnKind.DISPLAYPORT,
    "DisplayPort (embedded)": ConnKind.BUILT_IN,
    "Internal": ConnKind.BUILT_IN,
    "LVDS": ConnKind.BUILT_IN,
    "Miracast": ConnKind.WIRELESS,
    "Wired (indirect)": ConnKind.USB_ADAPTER,
    "Virtual (indirect)": ConnKind.VIRTUAL,
    "DVI": ConnKind.DVI,
    "VGA": ConnKind.VGA,
}

_DISPLAYLINK = re.compile(r"^dvi-i-\d+-\d+$", re.IGNORECASE)


def kind_of(connection: str, device_name: str) -> ConnKind:
    conn = (connection or "").strip()
    if conn:
        return _WINDOWS.get(conn, ConnKind.OTHER)
    name = (device_name or "").strip().lower()
    if name.startswith("hdmi"):
        return ConnKind.HDMI
    if name.startswith(("edp", "lvds", "dsi")):     # before "dp"
        return ConnKind.BUILT_IN
    if name.startswith(("dp", "displayport")):
        return ConnKind.DISPLAYPORT
    if _DISPLAYLINK.match(name):
        return ConnKind.USB_ADAPTER
    if name.startswith("dvi"):
        return ConnKind.DVI
    if name.startswith("vga"):
        return ConnKind.VGA
    if name.startswith("virtual"):
        return ConnKind.VIRTUAL
    return ConnKind.UNKNOWN
