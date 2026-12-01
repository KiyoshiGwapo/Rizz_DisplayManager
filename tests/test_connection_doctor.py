"""Connection kinds, the TV doctor, safe mode and system links."""
import pytest

from displaymanager.models.display import Capabilities, Monitor, VideoMode
from displaymanager.services import system_links
from displaymanager.services.display_service import DisplayService
from displaymanager.services.errors import DisplayError
from displaymanager.utils.connection_doctor import (
    NO_EXTERNAL_CHECKLIST, DiagState, diagnose, pick_target, safe_mode)
from displaymanager.utils.connection_kind import ConnKind, kind_of

OK = Capabilities()


def mon(dev, conn, connected=True, active=True, primary=False):
    return Monitor(device_name=dev, monitor_id=dev, name=dev, connection=conn,
                   connected=connected, active=active, primary=primary,
                   width=1920, height=1080, refresh=60)


LAPTOP = mon("\\\\.\\DISPLAY1", "Internal", primary=True)


@pytest.mark.parametrize("conn,kind", [
    ("HDMI", ConnKind.HDMI), ("DisplayPort", ConnKind.DISPLAYPORT),
    ("DisplayPort (embedded)", ConnKind.BUILT_IN), ("Internal", ConnKind.BUILT_IN),
    ("LVDS", ConnKind.BUILT_IN), ("Miracast", ConnKind.WIRELESS),
    ("Wired (indirect)", ConnKind.USB_ADAPTER), ("Virtual (indirect)", ConnKind.VIRTUAL),
    ("DVI", ConnKind.DVI), ("VGA", ConnKind.VGA), ("S-Video", ConnKind.OTHER)])
def test_kind_of_windows_strings(conn, kind):
    assert kind_of(conn, "\\\\.\\DISPLAY2") is kind


@pytest.mark.parametrize("name,kind", [
    ("HDMI-1", ConnKind.HDMI), ("HDMI-A-1", ConnKind.HDMI), ("eDP-1", ConnKind.BUILT_IN),
    ("LVDS-1", ConnKind.BUILT_IN), ("DSI-1", ConnKind.BUILT_IN),
    ("DP-2", ConnKind.DISPLAYPORT), ("DVI-I-1-1", ConnKind.USB_ADAPTER),
    ("DVI-D-0", ConnKind.DVI), ("VGA-1", ConnKind.VGA), ("Virtual-1", ConnKind.VIRTUAL),
    ("", ConnKind.UNKNOWN)])
def test_kind_of_linux_names(name, kind):
    assert kind_of("", name) is kind


def test_kind_properties():
    assert ConnKind.DISPLAYPORT.label == "DisplayPort / USB-C"
    assert ConnKind.HDMI.icon == "hdmi" and ConnKind.BUILT_IN.icon == "laptop"
    assert ConnKind.HDMI.is_external and not ConnKind.BUILT_IN.is_external
    assert not ConnKind.VIRTUAL.is_external and not ConnKind.UNKNOWN.is_external


def test_no_external():
    d = diagnose([LAPTOP], OK, False)
    assert d.state is DiagState.NO_EXTERNAL and d.title == "No TV found yet."
    assert d.fixes == ["redetect", "cast"] and len(d.checklist) == 5
    assert d.checklist == NO_EXTERNAL_CHECKLIST


def test_empty_connection_panel_not_external():
    d = diagnose([mon("\\\\.\\DISPLAY1", "")], OK, False)
    assert d.state is DiagState.NO_EXTERNAL


def test_external_off():
    hdmi = mon("\\\\.\\DISPLAY2", "HDMI", active=False)
    d = diagnose([LAPTOP, hdmi], OK, False)
    assert d.state is DiagState.EXTERNAL_OFF
    assert d.fixes == ["duplicate", "extend", "only"] and d.target == hdmi.device_name


def test_no_signal():
    hdmi = mon("\\\\.\\DISPLAY2", "HDMI")
    d = diagnose([LAPTOP, hdmi], OK, True)
    assert d.state is DiagState.NO_SIGNAL and d.fixes[0] == "safe"
    d = diagnose([LAPTOP, hdmi], OK, True, safe_available=False)
    assert d.fixes == ["redetect", "duplicate", "extend"]
    assert "similar" not in d.detail and "picture size" not in d.detail


def test_working():
    d = diagnose([LAPTOP, mon("\\\\.\\DISPLAY2", "HDMI")], OK, False)
    assert d.state is DiagState.WORKING and "sound" in d.fixes and d.tip


def test_read_only():
    hdmi = mon("\\\\.\\DISPLAY2", "HDMI", active=False)
    d = diagnose([LAPTOP, hdmi], Capabilities(False, False, False, "R"), False)
    assert d.state is DiagState.READ_ONLY and "R" in d.detail
    assert not {"duplicate", "extend", "only", "safe"} & set(d.fixes)
    d = diagnose([LAPTOP], Capabilities(False, False, False, "R"), False)
    assert d.state is DiagState.READ_ONLY and d.fixes == ["redetect", "cast"]


def test_pick_target():
    dp = mon("\\\\.\\DISPLAY2", "DisplayPort")
    hdmi = mon("\\\\.\\DISPLAY3", "HDMI")
    assert pick_target([dp, hdmi], [dp.device_name]) is dp
    assert pick_target([dp, hdmi], []) is hdmi
    dp3 = mon("\\\\.\\DISPLAY5", "DisplayPort")
    assert pick_target([dp3, dp], []) is dp
    assert pick_target([], []) is None


def test_safe_mode():
    m = VideoMode
    assert safe_mode([m(3840, 2160, 60), m(1920, 1080, 60)]) == m(1920, 1080, 60)
    assert safe_mode([m(3840, 2160, 30), m(1280, 720, 60), m(1600, 900, 60)]) == m(1600, 900, 60)
    assert safe_mode([m(3840, 2160, 60)]) == m(3840, 2160, 60)
    assert safe_mode([m(3840, 2160, 30)]) is None
    assert safe_mode([m(1920, 1080, 59)]) == m(1920, 1080, 59)
    assert safe_mode([m(1920, 1080, 59), m(1920, 1080, 60)]) == m(1920, 1080, 60)
    assert safe_mode([m(1280, 720, 59), m(1280, 720, 60)]) == m(1280, 720, 60)


class _Fake(DisplayService):
    def __init__(self, modes, portrait=False, active=True):
        super().__init__()
        self.modes, self.applied, self.portrait, self.active = modes, [], portrait, active

    def detect(self):
        from displaymanager.models.display import Orientation
        a = mon("A", "Internal", primary=True)
        b = mon("B", "HDMI", active=self.active)
        b.width, b.height, b.refresh = 3840, 2160, 30
        if self.portrait:
            b.orientation = Orientation.PORTRAIT
        return [a, b]

    def supported_modes(self, monitor):
        return self.modes

    snapshot = restore = set_extend = set_duplicate = redetect = lambda *a, **k: None

    def _apply(self, layout):
        self.applied.append(layout)


def test_set_safe_mode_applies():
    svc = _Fake([VideoMode(3840, 2160, 30), VideoMode(1920, 1080, 60)])
    svc.set_safe_mode("B")
    cfg = svc.applied[0].configs["B"]
    assert (cfg.width, cfg.height, cfg.refresh) == (1920, 1080, 60)
    assert svc.applied[0].configs["A"].width == 1920 and svc.applied[0].primary == "A"


def test_set_safe_mode_portrait_swaps():
    svc = _Fake([VideoMode(1920, 1080, 60)], portrait=True)
    svc.set_safe_mode("B")
    cfg = svc.applied[0].configs["B"]
    assert (cfg.width, cfg.height) == (1080, 1920)


def test_set_safe_mode_errors():
    with pytest.raises(DisplayError, match="not on"):
        _Fake([VideoMode(1920, 1080, 60)], active=False).set_safe_mode("B")
    with pytest.raises(DisplayError, match="not on"):
        _Fake([]).set_safe_mode("Z")
    with pytest.raises(DisplayError, match="No picture size"):
        _Fake([VideoMode(3840, 2160, 30)]).set_safe_mode("B")


def test_system_links_false_when_no_tool(monkeypatch):
    monkeypatch.setattr(system_links.sys, "platform", "linux")
    monkeypatch.setattr(system_links.shutil, "which", lambda c: None)
    monkeypatch.setattr(system_links.subprocess, "Popen",
                        lambda *a, **k: pytest.fail("must not spawn"))
    assert system_links.open_cast_settings() is False
    assert system_links.open_sound_settings() is False


def test_system_links_linux_spawns_first_found(monkeypatch):
    calls = []
    monkeypatch.setattr(system_links.sys, "platform", "linux")
    monkeypatch.setattr(system_links.shutil, "which",
                        lambda c: "/x/" + c if c == "pavucontrol" else None)
    monkeypatch.setattr(system_links.subprocess, "Popen", lambda cmd, **k: calls.append(cmd))
    assert system_links.open_sound_settings() is True
    assert calls == [["pavucontrol"]]


def test_system_links_windows(monkeypatch):
    opened = []
    monkeypatch.setattr(system_links.sys, "platform", "win32")
    monkeypatch.setattr(system_links.os, "startfile", opened.append, raising=False)
    assert system_links.open_sound_settings() is True and opened == ["ms-settings:sound"]

    def boom(uri):
        raise OSError("no")
    monkeypatch.setattr(system_links.os, "startfile", boom, raising=False)
    assert system_links.open_cast_settings() is False
    assert system_links.open_sound_settings() is False


def test_duplicate_mode_with_tv_is_working():
    src = mon("\\.\DISPLAY1", "Internal", primary=True)
    src.mirrors = ("HDMI",)
    d = diagnose([src], OK, False)
    assert d.state is DiagState.WORKING and d.target == src.device_name


def test_duplicate_mode_tv_no_signal():
    src = mon("\\.\DISPLAY1", "Internal", primary=True)
    src.mirrors = ("HDMI",)
    d = diagnose([src], OK, True)
    assert d.state is DiagState.NO_SIGNAL and d.target == src.device_name


def test_unknown_mirror_is_not_external():
    src = mon("\\.\DISPLAY1", "Internal", primary=True)
    src.mirrors = ("",)
    assert diagnose([src], OK, False).state is DiagState.NO_EXTERNAL


def test_displayport_linux_prefix():
    assert kind_of("", "DisplayPort-0") is ConnKind.DISPLAYPORT
    assert kind_of("", "eDP-1") is ConnKind.BUILT_IN
