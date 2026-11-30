"""RemoteViewPage tests (offscreen Qt, capture/input/hotkey patched)."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from dataclasses import dataclass

import pytest
from PySide6.QtCore import QObject, Signal

from displaymanager.pages import remote_view_page as rvp
from displaymanager.ui.widgets import remote_view_widget as rvw


@dataclass
class Mon:
    device_name: str
    name: str
    x: int = 0
    y: int = 0
    width: int = 1920
    height: int = 1080
    connected: bool = True
    active: bool = True

    @property
    def number(self):
        return int(self.device_name[-1])


class FakeState(QObject):
    monitorsChanged = Signal()
    themeChanged = Signal()

    def __init__(self, mons):
        super().__init__()
        self.monitors = mons
        self.theme = None

    @property
    def active(self):
        return [m for m in self.monitors if m.connected and m.active]

    def monitor(self, device):
        return next((m for m in self.monitors if m.device_name == device), None)


class FakeGrabber(QObject):
    frame = Signal(object)
    failed = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.running = False
        self.target = None

    def set_target(self, x, y, w, h):
        self.target = (x, y, w, h)

    def start(self):
        self.running = True

    def stop(self):
        self.running = False


class FakeHotkey(QObject):
    triggered = Signal()
    ok = True

    def register(self):
        return self.ok

    def unregister(self):
        pass


class Rec:
    def __init__(self):
        self.log = []

    def get_cursor_pos(self):
        return (0, 0)

    def set_cursor_pos(self, x, y):
        self.log.append(("set", x, y))

    def clip_cursor(self, x, y, w, h):
        self.log.append(("clip", x, y, w, h))

    def unclip_cursor(self):
        self.log.append(("unclip",))


@pytest.fixture
def page(monkeypatch):
    monkeypatch.setattr(rvp, "ScreenGrabber", FakeGrabber)
    monkeypatch.setattr(rvw, "GlobalHotkey", FakeHotkey)
    rec = Rec()
    monkeypatch.setattr(rvw, "winput", rec)
    FakeHotkey.ok = True
    state = FakeState([Mon("\\\\.\\DISPLAY1", "A"), Mon("\\\\.\\DISPLAY2", "B", x=1920)])
    p = rvp.RemoteViewPage(state)
    p.show()
    p.rec = rec
    return p, state


def test_picker_lists_active_monitors(page):
    p, state = page
    assert p.picker.count() == 2
    assert "Display 2" in p.picker.itemText(1)


def test_monitor_removed_ends_control_and_clears(page):
    p, state = page
    p.picker.setCurrentIndex(1)
    p.toggle_btn.click()
    assert p.view.controlling
    state.monitors = [state.monitors[0]]
    state.monitorsChanged.emit()
    assert not p.view.controlling
    assert p.view.monitor_rect == (0, 0, 0, 0)


def test_resolution_change_updates_rect(page):
    p, state = page
    p.picker.setCurrentIndex(1)
    state.monitors[1].width, state.monitors[1].height = 1280, 720
    state.monitorsChanged.emit()
    assert p.view.monitor_rect == (1920, 0, 1280, 720)
    assert p.grabber.target == (1920, 0, 1280, 720)


def test_hidden_page_stops_grabber(page):
    p, state = page
    assert p.grabber.running
    p.hide()
    assert not p.grabber.running
    p.show()
    assert p.grabber.running


def test_hotkey_unavailable_warns(page):
    p, state = page
    FakeHotkey.ok = False
    p.toggle_btn.click()
    assert not p.view.controlling
    assert "Space could not be reserved" in p.status.text()
    assert p.rec.log == []


def test_toggle_enters_and_releases(page):
    p, state = page
    p.toggle_btn.click()
    assert p.view.controlling
    assert p.toggle_btn.text() == "Release control"
    assert "Press Space to release" in p.status.text()
    p.toggle_btn.click()
    assert not p.view.controlling
    assert p.toggle_btn.text() == "Take control"


def test_monitor_removed_unclips_once(page):
    p, state = page
    p.picker.setCurrentIndex(1)
    p.toggle_btn.click()
    state.monitors = [state.monitors[0]]
    state.monitorsChanged.emit()
    assert p.rec.log.count(("unclip",)) == 1


def test_hiding_page_unclips(page):
    p, state = page
    p.toggle_btn.click()
    p.hide()
    assert not p.view.controlling
    assert p.rec.log.count(("unclip",)) == 1


def test_show_device_selects(page):
    p, state = page
    p.show_device("\\\\.\\DISPLAY2")
    assert p.picker.currentData() == "\\\\.\\DISPLAY2"


def test_show_device_unknown_noop(page):
    p, state = page
    before = p.picker.currentData()
    p.show_device("\\\\.\\DISPLAY9")
    assert p.picker.currentData() == before
