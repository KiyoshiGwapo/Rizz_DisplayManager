from displaymanager.models.display import Layout, MonitorConfig, Orientation
from displaymanager.services.linux import xrandr, sysfs, session

XRANDR = """Screen 0: minimum 8 x 8, current 1920 x 1080, maximum 32767 x 32767
eDP-1 connected primary 1920x1080+0+0 (normal left inverted right x axis y axis) 344mm x 194mm
   1920x1080     60.02*+  48.00
   1280x720      60.00
HDMI-1 connected (normal left inverted right x axis y axis)
   3840x2160     30.00 +  25.00
   1920x1080     60.00    50.00
DP-1 disconnected (normal left inverted right x axis y axis)
"""


def test_parse_laptop_and_tv_off():
    outs = {o.name: o for o in xrandr.parse_query(XRANDR)}
    e = outs["eDP-1"]
    assert e.connected and e.active and e.primary
    assert (e.x, e.y, e.width, e.height) == (0, 0, 1920, 1080)
    assert e.refresh == 60 and e.rotation == "normal"
    assert e.preferred == (1920, 1080, 60)
    h = outs["HDMI-1"]
    assert h.connected and not h.active
    assert h.preferred == (3840, 2160, 30)
    assert (1920, 1080, 60) in h.modes and (1920, 1080, 50) in h.modes
    assert not outs["DP-1"].connected


def test_parse_rotated_and_extended():
    text = ("HDMI-1 connected 1080x1920+1920+0 left (normal left inverted right x axis y axis) 1mm x 1mm\n"
            "   1920x1080     60.00*+\n")
    o = xrandr.parse_query(text)[0]
    assert o.active and o.rotation == "left"
    assert (o.x, o.width, o.height) == (1920, 1080, 1920)
    assert o.refresh == 60


def _layout():
    return Layout({
        "eDP-1": MonitorConfig("eDP-1", True, 0, 0, 1920, 1080, 60, Orientation.LANDSCAPE),
        "HDMI-1": MonitorConfig("HDMI-1", True, 1920, 0, 1080, 1920, 60, Orientation.PORTRAIT),
    }, "eDP-1")


def test_build_apply_args():
    args = xrandr.build_apply_args(_layout(), ["eDP-1", "HDMI-1", "DP-1"])
    assert args == ["xrandr", "--output", "eDP-1", "--mode", "1920x1080", "--rate", "60",
                    "--pos", "0x0", "--rotate", "normal", "--primary",
                    "--output", "HDMI-1", "--mode", "1920x1080", "--rate", "60",
                    "--pos", "1920x0", "--rotate", "left"]


def test_build_apply_args_off():
    lay = _layout()
    lay.configs["HDMI-1"].enabled = False
    args = xrandr.build_apply_args(lay, [])
    assert args[-3:] == ["--output", "HDMI-1", "--off"]


def test_build_apply_args_turns_off_active_unlisted():
    outs = xrandr.parse_query(XRANDR)
    lay = Layout({"HDMI-1": MonitorConfig("HDMI-1", True, 0, 0, 1920, 1080, 60)}, "HDMI-1")
    args = xrandr.build_apply_args(lay, outs)
    assert args[-3:] == ["--output", "eDP-1", "--off"]
    assert "DP-1" not in args


def test_read_connectors(tmp_path):
    a = tmp_path / "card0-HDMI-A-1"
    a.mkdir()
    (a / "status").write_text("connected\n")
    (a / "modes").write_text("1920x1080\n1920x1080\n1280x720\n")
    b = tmp_path / "card0-eDP-1"
    b.mkdir()
    (b / "status").write_text("disconnected")
    (tmp_path / "card0").mkdir()
    got = {c.name: c for c in sysfs.read_connectors(tmp_path)}
    assert got["HDMI-A-1"] == sysfs.Connector("HDMI-A-1", True, "", [(1920, 1080), (1280, 720)])
    assert not got["eDP-1"].connected
    assert "card0" not in got
    assert sysfs.read_connectors(tmp_path / "missing") == []


def test_edid_model(tmp_path):
    d = tmp_path / "card0-DP-1"
    d.mkdir()
    (d / "status").write_text("connected")
    edid = bytearray(128)
    edid[54:72] = b"\x00\x00\x00\xfc\x00" + b"TestMon\n" + b" " * 5
    (d / "edid").write_bytes(bytes(edid))
    assert sysfs.read_connectors(tmp_path)[0].model == "TestMon"


def test_detect_session():
    yes, no = (lambda n: "/usr/bin/" + n), (lambda n: None)
    assert session.detect_session({"XDG_SESSION_TYPE": "wayland", "DISPLAY": ":0"}, yes) == "wayland"
    assert session.detect_session({"WAYLAND_DISPLAY": "wayland-0"}, yes) == "wayland"
    assert session.detect_session({"DISPLAY": ":0"}, yes) == "x11"
    assert session.detect_session({"DISPLAY": ":0"}, no) == "headless"
    assert session.detect_session({}, yes) == "headless"


def test_unknown_connection_header_starts_its_own_output():
    text = ("eDP-1 connected primary 1920x1080+0+0 (normal) 344mm x 194mm\n"
            "   1920x1080     60.02*+\n"
            "DP-2 unknown connection (normal left inverted right x axis y axis)\n"
            "   1024x768      60.00\n")
    outs = {o.name: o for o in xrandr.parse_query(text)}
    assert not outs["DP-2"].connected
    assert outs["eDP-1"].modes == [(1920, 1080, 60)]
