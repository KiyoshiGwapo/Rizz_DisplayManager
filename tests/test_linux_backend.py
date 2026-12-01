"""Linux display backend + capability gating in the UI (no real subprocess, X server or input)."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import subprocess
import sys
import types

import pytest
from PySide6.QtCore import QObject, Signal

from displaymanager.models.display import Capabilities, Layout, MonitorConfig
from displaymanager.services.display_service import Snapshot
from displaymanager.services.errors import DisplayError
from displaymanager.services.linux.backend import WAYLAND_REASON, LinuxDisplayService

XRANDR = """Screen 0: minimum 8 x 8, current 1920 x 1080, maximum 32767 x 32767
eDP-1 connected primary 1920x1080+0+0 (normal left inverted right x axis y axis) 344mm x 194mm
   1920x1080     60.02*+  48.00
   1280x720      60.00
HDMI-1 connected (normal left inverted right x axis y axis)
   3840x2160     30.00 +  25.00
   1920x1080     60.00    50.00
DP-1 disconnected (normal left inverted right x axis y axis)
"""


def cp(rc=0, out="", err=""):
    return subprocess.CompletedProcess([], rc, out, err)


class FakeRunner:
    def __init__(self, outputs=None):
        self.outputs = {("xrandr", "--current"): cp(out=XRANDR),
                        ("xrandr", "--query"): cp(out=XRANDR)}
        self.outputs.update(outputs or {})
        self.calls = []

    def __call__(self, cmd, **kw):
        self.calls.append(list(cmd))
        for n in (len(cmd), 2, 1):
            r = self.outputs.get(tuple(cmd[:n]))
            if r is not None:
                if isinstance(r, Exception):
                    raise r
                return r
        return cp()

    def apply_calls(self):
        return [c for c in self.calls if c not in (["xrandr", "--current"], ["xrandr", "--query"])]


@pytest.fixture
def xlib(monkeypatch):
    monkeypatch.setitem(sys.modules, "Xlib", types.ModuleType("Xlib"))


def x11(runner, tmp_path):
    return LinuxDisplayService("x11", runner, tmp_path)


def test_detect_x11_maps_outputs(xlib, tmp_path):
    r = FakeRunner()
    svc = x11(r, tmp_path)
    mons = {m.device_name: m for m in svc.detect()}
    assert set(mons) == {"eDP-1", "HDMI-1"}
    e, h = mons["eDP-1"], mons["HDMI-1"]
    assert e.primary and e.active and e.monitor_id == "eDP-1" and e.connection == ""
    assert (e.width, e.height, e.refresh) == (1920, 1080, 60)
    assert h.connected and not h.active and not h.primary
    assert svc.capabilities == Capabilities(True, True, True, "")
    assert r.calls[0] == ["xrandr", "--current"]


def test_detect_uses_edid_model(xlib, tmp_path):
    d = tmp_path / "card0-HDMI-A-1"
    d.mkdir()
    (d / "status").write_text("connected")
    edid = bytearray(128)
    edid[54:72] = b"\x00\x00\x00\xfc\x00LG TV\n" + b" " * 7
    (d / "edid").write_bytes(bytes(edid))
    mons = {m.device_name: m for m in x11(FakeRunner(), tmp_path).detect()}
    assert mons["HDMI-1"].name == "LG TV"
    assert mons["eDP-1"].name == "eDP-1"


def test_no_xlib_disables_control(monkeypatch, tmp_path):
    monkeypatch.setitem(sys.modules, "Xlib", None)
    caps = x11(FakeRunner(), tmp_path).capabilities
    assert caps.can_apply and caps.can_capture and not caps.can_control
    assert caps.reason == "Install python-xlib to control screens from the app."


@pytest.mark.parametrize("exc", [FileNotFoundError("xrandr"),
                                 subprocess.TimeoutExpired("xrandr", 10)])
def test_detect_missing_xrandr_raises_display_error(xlib, tmp_path, exc):
    svc = x11(FakeRunner({("xrandr", "--current"): exc}), tmp_path)
    with pytest.raises(DisplayError, match="Could not read displays from xrandr"):
        svc.detect()


def test_detect_nonzero_exit_raises(xlib, tmp_path):
    svc = x11(FakeRunner({("xrandr", "--current"): cp(1, "", "boom")}), tmp_path)
    with pytest.raises(DisplayError, match="boom"):
        svc.detect()


def test_apply_failure_raises_with_stderr(xlib, tmp_path):
    r = FakeRunner({("xrandr", "--output"): cp(1, "", "xrandr: Configure crtc 0 failed\n")})
    with pytest.raises(DisplayError, match="Configure crtc 0 failed"):
        x11(r, tmp_path).set_extend()


def test_supported_modes_landscape_sorted(xlib, tmp_path):
    svc = x11(FakeRunner(), tmp_path)
    h = next(m for m in svc.detect() if m.device_name == "HDMI-1")
    modes = svc.supported_modes(h)
    assert (modes[0].width, modes[0].height, modes[0].refresh) == (3840, 2160, 30)
    assert modes[-1].width == 1280 or modes[-1].refresh == 50


def test_set_extend_places_left_to_right(xlib, tmp_path):
    r = FakeRunner()
    x11(r, tmp_path).set_extend()
    args = r.apply_calls()[0]
    s = " ".join(args)
    assert "--output eDP-1 --mode 1920x1080 --rate 60 --pos 0x0" in s
    assert "--output HDMI-1 --mode 3840x2160 --rate 30 --pos 1920x0" in s
    assert args.count("--primary") == 1 and args.index("--primary") < args.index("HDMI-1")


def test_set_duplicate_uses_common_mode(xlib, tmp_path):
    r = FakeRunner()
    x11(r, tmp_path).set_duplicate()
    s = " ".join(r.apply_calls()[0])
    assert "--output eDP-1 --mode 1920x1080 --rate 60 --pos 0x0" in s
    assert "--output HDMI-1 --mode 1920x1080 --rate 60 --pos 0x0" in s


def test_set_duplicate_without_common_size_uses_same_as(xlib, tmp_path):
    text = ("A-1 connected primary 1024x768+0+0 (normal)\n   1024x768   60.00*+\n"
            "B-2 connected (normal)\n   800x600   60.00 +\n")
    r = FakeRunner({("xrandr", "--current"): cp(out=text)})
    x11(r, tmp_path).set_duplicate()
    assert r.apply_calls() == [["xrandr", "--output", "A-1", "--auto",
                                "--output", "B-2", "--auto", "--same-as", "A-1"]]


def test_restore_turns_off_unlisted(xlib, tmp_path):
    r = FakeRunner()
    svc = x11(r, tmp_path)
    snap = svc.snapshot()
    assert snap.config is None and list(snap.layout.configs) == ["eDP-1"]
    r.outputs[("xrandr", "--current")] = cp(out=XRANDR.replace(
        "HDMI-1 connected (", "HDMI-1 connected 1920x1080+1920+0 ("))
    svc.restore(snap)
    args = r.apply_calls()[0]
    assert args[-3:] == ["--output", "HDMI-1", "--off"]


def test_redetect_runs_query_and_swallows_errors(xlib, tmp_path):
    r = FakeRunner({("xrandr", "--query"): FileNotFoundError("x")})
    x11(r, tmp_path).redetect()
    assert r.calls == [["xrandr", "--query"]]


def _wayland_root(tmp_path):
    for n, mode in [("eDP-1", "1920x1080\n"), ("HDMI-A-1", "1280x720\n")]:
        d = tmp_path / f"card0-{n}"
        d.mkdir()
        (d / "status").write_text("connected")
        (d / "modes").write_text(mode)
    off = tmp_path / "card0-DP-1"
    off.mkdir()
    (off / "status").write_text("disconnected")


def test_wayland_is_read_only(tmp_path):
    _wayland_root(tmp_path)
    r = FakeRunner()
    svc = LinuxDisplayService("wayland", r, tmp_path)
    assert svc.capabilities == Capabilities(False, False, False, WAYLAND_REASON)
    mons = svc.detect()
    assert [(m.device_name, m.x, m.width, m.primary, m.refresh) for m in mons] == [
        ("eDP-1", 0, 1920, True, 60), ("HDMI-A-1", 1920, 1280, False, 60)]
    for call in (svc.set_extend, svc.set_duplicate):
        with pytest.raises(DisplayError) as ei:
            call()
        assert str(ei.value) == WAYLAND_REASON
    svc.restore(svc.snapshot())          # quiet: nothing could have changed
    assert r.calls == []


def test_factory_picks_linux(monkeypatch):
    from displaymanager.services import display_service as ds
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setenv("XDG_SESSION_TYPE", "wayland")
    assert isinstance(ds.create_display_service(), LinuxDisplayService)


def test_show_only_message_is_neutral():
    import inspect
    from displaymanager.services import display_service as ds
    assert "The display could not be turned on." in inspect.getsource(ds.DisplayService.show_only)


# ------------------------------------------------------------------ UI gating
class _Svc:
    capabilities = Capabilities(False, False, False, "R")


class _Mon:
    device_name, name, x, y, width, height = "eDP-1", "A", 0, 0, 1920, 1080
    connected = active = True
    number = 1
    primary = True


class _State(QObject):
    monitorsChanged = Signal()
    themeChanged = Signal()

    def __init__(self):
        super().__init__()
        self.service = _Svc()
        self.theme = None
        self.monitors = [_Mon()]

    @property
    def active(self):
        return self.monitors

    def monitor(self, d):
        return next((m for m in self.monitors if m.device_name == d), None)


class _Grab(QObject):
    frame = Signal(object)
    failed = Signal(str)
    started = 0

    def set_target(self, *a):
        pass

    def set_targets(self, *a):
        pass

    def start(self):
        type(self).started += 1

    def stop(self):
        pass


def test_remote_view_gated_by_capabilities(monkeypatch):
    from displaymanager.pages import remote_view_page as rvp
    _Grab.started = 0
    monkeypatch.setattr(rvp, "ScreenGrabber", _Grab)
    page = rvp.RemoteViewPage(_State())
    page.show()
    assert page.warning.text() == "R"
    assert not page.toggle_btn.isEnabled()
    assert _Grab.started == 0


def test_remote_view_control_only_disabled(monkeypatch):
    from displaymanager.pages import remote_view_page as rvp
    _Grab.started = 0
    monkeypatch.setattr(rvp, "ScreenGrabber", _Grab)
    st = _State()
    st.service.capabilities = Capabilities(True, True, False, "no xlib")
    page = rvp.RemoteViewPage(st)
    page.show()
    assert page.warning.text() == "no xlib"
    assert not page.toggle_btn.isEnabled()
    assert _Grab.started == 1


def test_live_wall_gated_by_capabilities(monkeypatch):
    from displaymanager.pages import live_wall_page as lwp
    _Grab.started = 0
    monkeypatch.setattr(lwp, "MultiGrabber", _Grab)
    page = lwp.LiveWallPage(_State())
    page.show()
    assert page.status.text() == "R"
    assert _Grab.started == 0


def test_extend_and_duplicate_clear_modes_cache(xlib, tmp_path):
    svc = x11(FakeRunner(), tmp_path)
    h = next(m for m in svc.detect() if m.device_name == "HDMI-1")
    svc.supported_modes(h)
    assert svc._modes_cache
    svc.set_extend()
    assert not svc._modes_cache
    svc.supported_modes(h)
    svc.set_duplicate()
    assert not svc._modes_cache


def test_restore_on_read_only_session_is_quiet(tmp_path):
    r = FakeRunner()
    svc = LinuxDisplayService("wayland", r, tmp_path)
    svc.restore(Snapshot(None, Layout()))
    assert r.calls == []


def test_detect_uses_current_but_redetect_probes(xlib, tmp_path):
    r = FakeRunner()
    svc = x11(r, tmp_path)
    svc.detect()
    svc.redetect()
    assert r.calls == [["xrandr", "--current"], ["xrandr", "--query"]]


def test_restore_drops_unplugged_outputs_and_repicks_primary(xlib, tmp_path):
    r = FakeRunner()
    svc = x11(r, tmp_path)
    layout = Layout(primary="HDMI-1")
    layout.configs["HDMI-1"] = MonitorConfig("HDMI-1", True, 0, 0, 1920, 1080, 60)
    layout.configs["DP-1"] = MonitorConfig("DP-1", True, 1920, 0, 1920, 1080, 60)
    layout.configs["eDP-1"] = MonitorConfig("eDP-1", True, 0, 0, 1920, 1080, 60)
    # DP-1 is disconnected now, HDMI-1 stays -> only HDMI-1/eDP-1 are applied
    svc.restore(Snapshot(None, layout))
    s = " ".join(r.apply_calls()[0])
    assert "--output DP-1 " not in s and "--output eDP-1 --mode" in s
    r2 = FakeRunner()
    layout2 = Layout(primary="DP-1")
    layout2.configs["DP-1"] = MonitorConfig("DP-1", True, 0, 0, 1920, 1080, 60)
    layout2.configs["eDP-1"] = MonitorConfig("eDP-1", True, 0, 0, 1920, 1080, 60)
    x11(r2, tmp_path).restore(Snapshot(None, layout2))
    args = r2.apply_calls()[0]
    assert args.count("--primary") == 1 and "DP-1" not in args[1:]
