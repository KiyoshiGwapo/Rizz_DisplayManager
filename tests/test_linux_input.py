"""Linux input/hotkey with a fake Xlib package. No real X server, hotkey or input."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import sys
import types

import pytest

from displaymanager.services.linux import input as linput


class BadAccess(Exception):
    pass


class FakeRoot:
    def __init__(self, disp):
        self.d = disp

    def query_pointer(self):
        return types.SimpleNamespace(root_x=self.d.pos[0], root_y=self.d.pos[1])

    def warp_pointer(self, x, y):
        self.d.warps.append((x, y))
        self.d.pos = (x, y)

    def grab_key(self, key, mod, owner, pm, km, onerror=None):
        if self.d.deny and onerror:
            onerror(BadAccess(), None)
            return
        self.d.grabs.add((key, mod))

    def ungrab_key(self, key, mod, onerror=None):
        self.d.grabs.discard((key, mod))


class FakeDisplay:
    deny = False
    broken = False
    last = None

    def __init__(self):
        self.pos = (5000, 10)
        self.warps, self.grabs = [], set()
        self.root = FakeRoot(self)
        self.synced = 0
        FakeDisplay.last = self

    def screen(self):
        if self.broken:
            raise RuntimeError("dead connection")
        return types.SimpleNamespace(root=self.root)

    def sync(self):
        self.synced += 1

    def keysym_to_keycode(self, ks):
        return 65

    def fileno(self):
        return -1

    def pending_events(self):
        return 0

    def close(self):
        pass


@pytest.fixture
def xlib(monkeypatch):
    pkg = types.ModuleType("Xlib")
    disp = types.ModuleType("Xlib.display")
    disp.Display = FakeDisplay
    X = types.ModuleType("Xlib.X")
    X.LockMask, X.Mod2Mask, X.GrabModeAsync, X.KeyPress = 2, 16, 1, 2
    err = types.ModuleType("Xlib.error")
    err.BadAccess = BadAccess
    pkg.display, pkg.X, pkg.error = disp, X, err
    for n, m in (("Xlib", pkg), ("Xlib.display", disp), ("Xlib.X", X), ("Xlib.error", err)):
        monkeypatch.setitem(sys.modules, n, m)
    linput._display = None
    linput._clip = None
    FakeDisplay.deny = FakeDisplay.broken = False
    yield FakeDisplay
    linput._display = None
    linput._clip = None


def test_clip_warps_back_inside(xlib):
    linput.clip_cursor(0, 0, 1920, 1080)
    assert xlib.last.warps == [(1919, 10)]


def test_clip_inside_does_not_warp(xlib):
    linput.get_cursor_pos()
    xlib.last.pos = (100, 100)
    linput.clip_cursor(0, 0, 1920, 1080)
    assert xlib.last.warps == []


def test_set_and_get_cursor(xlib):
    linput.set_cursor_pos(7, 8)
    assert xlib.last.warps == [(7, 8)] and xlib.last.synced == 1
    assert linput.get_cursor_pos() == (7, 8)


def test_unclip_never_raises(xlib):
    linput.clip_cursor(0, 0, 10, 10)
    xlib.last.broken = True
    linput.unclip_cursor()
    assert linput._clip is None


def test_missing_xlib_raises_oserror(monkeypatch):
    monkeypatch.setitem(sys.modules, "Xlib", None)
    linput._display = None
    with pytest.raises(OSError):
        linput.get_cursor_pos()


def test_xlib_failure_is_oserror(xlib):
    linput.get_cursor_pos()
    xlib.last.broken = True
    with pytest.raises(OSError):
        linput.get_cursor_pos()


def test_hotkey_register_false_without_xlib(monkeypatch):
    from displaymanager.services.linux.hotkey import GlobalHotkey
    monkeypatch.setitem(sys.modules, "Xlib", None)
    assert GlobalHotkey().register() is False


def test_hotkey_register_grabs_all_lock_combos(xlib):
    from displaymanager.services.linux.hotkey import GlobalHotkey
    hk = GlobalHotkey()
    assert hk.register() is True
    assert {m for _, m in xlib.last.grabs} == {0, 2, 16, 18}
    hk.unregister()
    assert xlib.last.grabs == set()
    hk.unregister()


def test_hotkey_register_false_on_badaccess(xlib):
    from displaymanager.services.linux.hotkey import GlobalHotkey
    xlib.deny = True
    hk = GlobalHotkey()
    assert hk.register() is False
    assert xlib.last.grabs == set()


def test_hotkey_read_failure_disables_notifier_and_ends_control_once(xlib, monkeypatch):
    import socket
    from displaymanager.services.linux.hotkey import GlobalHotkey
    a, b = socket.socketpair()      # a real fd so the QSocketNotifier is valid
    monkeypatch.setattr(FakeDisplay, "fileno", lambda self: a.fileno())
    hk = GlobalHotkey()
    assert hk.register() is True
    assert hk._notifier.isEnabled() is True

    def boom():
        raise RuntimeError("connection closed")

    xlib.last.pending_events = boom
    got = []
    hk.triggered.connect(lambda: got.append(1))
    hk._on_readable()
    assert got == [1]
    assert hk._notifier.isEnabled() is False
    hk._on_readable()
    assert got == [1]
    hk.unregister()
    a.close()
    b.close()
