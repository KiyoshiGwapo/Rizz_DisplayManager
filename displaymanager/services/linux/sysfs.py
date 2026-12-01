"""Read DRM connector info from /sys/class/drm. Never raises on unreadable files."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Connector:
    name: str
    connected: bool
    model: str = ""
    modes: list[tuple[int, int]] = field(default_factory=list)


def _text(p: Path) -> str:
    try:
        return p.read_text(errors="replace")
    except Exception:
        return ""


def _edid_model(p: Path) -> str:
    try:
        data = p.read_bytes()
    except Exception:
        return ""
    for off in (54, 72, 90, 108):
        d = data[off:off + 18]
        if len(d) == 18 and d[:4] == b"\x00\x00\x00\xfc":
            return d[5:].split(b"\n")[0].decode("ascii", "replace").strip()
    return ""


def read_connectors(root: Path = Path("/sys/class/drm")) -> list[Connector]:
    try:
        dirs = sorted(root.iterdir())
    except Exception:
        return []
    out: list[Connector] = []
    for d in dirs:
        m = re.match(r"^card\d+-(.+)$", d.name)
        if not m:
            continue
        modes: list[tuple[int, int]] = []
        for line in _text(d / "modes").splitlines():
            mm = re.match(r"^\s*(\d+)x(\d+)", line)
            if mm:
                t = (int(mm.group(1)), int(mm.group(2)))
                if t not in modes:
                    modes.append(t)
        out.append(Connector(m.group(1), _text(d / "status").strip() == "connected",
                             _edid_model(d / "edid"), modes))
    return out
