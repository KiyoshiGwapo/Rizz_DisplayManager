"""Pure parsing/building for `xrandr`. No subprocess, no Qt, no Linux-only imports."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from displaymanager.models.display import Layout

_HEADER = re.compile(r"^(?P<name>\S+)\s+(?P<state>connected|disconnected|unknown connection)\b(?P<rest>.*)$")
_GEOM = re.compile(r"(\d+)x(\d+)\+(-?\d+)\+(-?\d+)")
_MODE = re.compile(r"^\s+(\d+)x(\d+)\S*\s+(.*)$")
_RATE = re.compile(r"(\d+(?:\.\d+)?)\s*([*+]*)")
_ROT = {0: "normal", 1: "left", 2: "inverted", 3: "right"}
_ROT_REV = {v: k for k, v in _ROT.items()}


@dataclass
class XOutput:
    name: str
    connected: bool
    active: bool = False
    primary: bool = False
    x: int = 0
    y: int = 0
    width: int = 0
    height: int = 0
    refresh: int = 0
    rotation: str = "normal"
    modes: list[tuple[int, int, int]] = field(default_factory=list)
    preferred: tuple[int, int, int] | None = None


def parse_query(text: str) -> list[XOutput]:
    outputs: list[XOutput] = []
    cur: XOutput | None = None
    for line in text.splitlines():
        m = _HEADER.match(line)
        if m and not line.startswith((" ", "\t")):
            rest = m.group("rest")
            cur = XOutput(m.group("name"), m.group("state") == "connected")
            cur.primary = bool(re.match(r"\s+primary\b", rest))
            g = _GEOM.search(rest.split("(")[0])
            if g and cur.connected:
                cur.active = True
                cur.width, cur.height, cur.x, cur.y = (int(v) for v in g.groups())
                after = rest[g.end():].split()
                if after and after[0] in ("left", "inverted", "right"):
                    cur.rotation = after[0]
            outputs.append(cur)
            continue
        mm = _MODE.match(line)
        if mm and cur is not None:
            w, h = int(mm.group(1)), int(mm.group(2))
            for rate, marks in _RATE.findall(mm.group(3)):
                r = round(float(rate))
                if (w, h, r) not in cur.modes:
                    cur.modes.append((w, h, r))
                if "*" in marks:
                    cur.refresh = r
                if "+" in marks and cur.preferred is None:
                    cur.preferred = (w, h, r)
    return outputs


def build_apply_args(layout: Layout, all_outputs: list) -> list[str]:
    """Build the xrandr command for `layout`.

    `all_outputs` may hold XOutput objects (active ones missing from the layout get
    `--off`) or plain names (no activity info, so only the layout is applied).
    """
    args = ["xrandr"]
    for name, cfg in layout.configs.items():
        args += ["--output", name]
        if not cfg.enabled:
            args.append("--off")
            continue
        w, h = cfg.native_size
        args += ["--mode", f"{w}x{h}", "--rate", str(cfg.refresh),
                 "--pos", f"{cfg.x}x{cfg.y}", "--rotate", _ROT[int(cfg.orientation)]]
        if name == layout.primary:
            args.append("--primary")
    for o in all_outputs:
        if isinstance(o, XOutput) and o.active and o.name not in layout.configs:
            args += ["--output", o.name, "--off"]
    return args
