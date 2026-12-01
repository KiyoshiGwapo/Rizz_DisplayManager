"""Plain-language "what is wrong with my TV?" rules. Pure: no Qt, no OS calls."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

from ..models.display import Capabilities, Monitor, VideoMode
from .connection_kind import ConnKind, kind_of


class DiagState(Enum):
    NO_EXTERNAL = "no_external"
    EXTERNAL_OFF = "external_off"
    NO_SIGNAL = "no_signal"
    WORKING = "working"
    READ_ONLY = "read_only"


@dataclass
class Diagnosis:
    state: DiagState
    title: str
    detail: str
    target: str
    fixes: list[str] = field(default_factory=list)
    checklist: list[str] = field(default_factory=list)
    tip: str = ""


_ITEM_INPUT = ("Press Input or Source on the TV remote and pick the HDMI port you used "
               "(HDMI 1, 2 or 3).")
_ITEM_PORT = "Try another HDMI port on the TV, or another cable."

NO_EXTERNAL_CHECKLIST = [
    "Push the HDMI cable in firmly at both ends.",
    "Turn the TV on.",
    _ITEM_INPUT,
    _ITEM_PORT,
    "Some laptops need a key press to send the picture out: Fn plus the key with a screen icon.",
]
NO_SIGNAL_CHECKLIST = [_ITEM_INPUT, _ITEM_PORT]

_SOUND_TIP = "No sound on the TV? Pick the TV in Sound settings."


def _external(m: Monitor) -> bool:
    return m.connected and kind_of(m.connection, m.device_name).is_external


def _mirrors_external(m: Monitor) -> bool:
    return any(kind_of(c, "").is_external for c in m.mirrors)


def pick_target(externals: list[Monitor], newest: list[str]) -> Monitor | None:
    """Newest device that is present, else the first HDMI one, else the lowest number."""
    if not externals:
        return None
    by_name = {m.device_name: m for m in externals}
    for dev in reversed(list(newest)):
        if dev in by_name:
            return by_name[dev]
    for m in externals:
        if kind_of(m.connection, m.device_name) is ConnKind.HDMI:
            return m
    return min(externals, key=lambda m: m.number)


def diagnose(monitors: list[Monitor], caps: Capabilities, tv_no_signal: bool,
             newest: list[str] = (), safe_available: bool = True) -> Diagnosis:
    externals = [m for m in monitors if _external(m)]
    active = [m for m in externals if m.active]
    # Duplicate mode: one source drives the laptop panel and the TV, so the TV is a
    # "mirror" of an active monitor rather than a monitor of its own.
    for m in monitors:
        if m.connected and m.active and m not in active and _mirrors_external(m):
            active.append(m)
    externals = externals + [m for m in active if m not in externals]

    if not externals:
        d = Diagnosis(
            DiagState.NO_EXTERNAL, "No TV found yet.",
            "The laptop can't see a TV or second screen. Check the steps below, "
            "then tap \"Look for screens again\".",
            "", ["redetect", "cast"], list(NO_EXTERNAL_CHECKLIST))
    elif not active:
        t = pick_target(externals, newest)
        d = Diagnosis(
            DiagState.EXTERNAL_OFF,
            "Your TV is plugged in, but the laptop isn't sending it a picture.",
            "Pick how you want to use the TV.",
            t.device_name, ["duplicate", "extend", "only"], [])
    else:
        t = pick_target(active, newest)
        if tv_no_signal:
            fixes = ["safe", "redetect", "duplicate", "extend"]
            if not safe_available:
                fixes.remove("safe")
            detail = ("Try a picture size that most TVs accept, or check the steps below."
                      if safe_available else
                      "Check the steps below, or try the buttons to change how the TV is used.")
            d = Diagnosis(
                DiagState.NO_SIGNAL,
                "The laptop is sending a picture the TV may not accept.",
                detail,
                t.device_name, fixes, list(NO_SIGNAL_CHECKLIST))
        else:
            d = Diagnosis(
                DiagState.WORKING, "Your TV is working.",
                "The TV is getting a picture from this laptop.",
                t.device_name, ["sound", "duplicate", "extend"], [], _SOUND_TIP)

    if not caps.can_apply:
        d.state = DiagState.READ_ONLY
        d.detail = f"{d.detail}\n\n{caps.reason}"
        d.fixes = [f for f in d.fixes if f in ("cast", "sound", "redetect")]
    return d


def safe_mode(modes: list[VideoMode]) -> VideoMode | None:
    """A picture size nearly every TV accepts: 1080p60, else the biggest <=1080p at 60 Hz,
    else the biggest 60 Hz mode, else None. 59 Hz (59.94) counts as 60; exact 60 wins ties."""
    at60 = [m for m in modes if m.refresh in (59, 60)]
    exact = [m for m in at60 if (m.width, m.height) == (1920, 1080)]
    if exact:
        return max(exact, key=lambda m: m.refresh == 60)
    small = [m for m in at60 if m.width <= 1920 and m.height <= 1080]
    pool = small or at60
    if not pool:
        return None
    return max(pool, key=lambda m: (m.width * m.height, m.refresh == 60))
