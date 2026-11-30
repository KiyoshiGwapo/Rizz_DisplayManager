"""LiveWallPage tests (offscreen Qt, grabber patched)."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from dataclasses import dataclass

import pytest
from PySide6.QtCore import QObject, QPoint, Qt, Signal
from PySide6.QtGui import QImage
from PySide6.QtTest import QTest

from displaymanager.pages import live_wall_page as lwp

D1, D2, D3 = "\\\\.\\DISPLAY1", "\\\\.\\DISPLAY2", "\\\\.\\DISPLAY3"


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

    @property
    def active(self):
        return [m for m in self.monitors if m.connected and m.active]


class FakeMulti(QObject):
    frame = Signal(str, QImage)
    failed = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.targets_log = []
        self.starts = 0
        self.stops = 0

    def set_targets(self, t):
        self.targets_log.append(dict(t))

    def start(self):
        self.starts += 1

    def stop(self):
        self.stops += 1


def make(monkeypatch, mons):
    monkeypatch.setattr(lwp, "MultiGrabber", FakeMulti)
    state = FakeState(mons)
    return lwp.LiveWallPage(state), state


@pytest.fixture
def mons():
    return [Mon(D1, "A"), Mon(D2, "B", x=1920), Mon(D3, "C", active=False)]


def test_one_tile_per_active_monitor(monkeypatch, mons):
    page, _ = make(monkeypatch, mons)
    assert set(page.tiles) == {D1, D2}
    assert "Display 1 - A" in page.tiles[D1].title.text()
    assert "1920x1080" in page.tiles[D1].sub.text()


def test_click_emits_device(monkeypatch, mons):
    page, _ = make(monkeypatch, mons)
    got = []
    page.monitorOpened.connect(got.append)
    QTest.mouseClick(page.tiles[D2], Qt.MouseButton.LeftButton)
    assert got == [D2]


def test_frame_routed_to_tile(monkeypatch, mons):
    page, _ = make(monkeypatch, mons)
    assert page.tiles[D1].has_frame is False
    page.grabber.frame.emit(D1, QImage(64, 36, QImage.Format.Format_RGB32))
    assert page.tiles[D1].has_frame is True
    assert page.tiles[D2].has_frame is False


def test_frame_for_unknown_device_ignored(monkeypatch, mons):
    page, _ = make(monkeypatch, mons)
    page.grabber.frame.emit("nope", QImage(64, 36, QImage.Format.Format_RGB32))


def test_rebuild_on_monitors_changed(monkeypatch, mons):
    page, state = make(monkeypatch, mons)
    state.monitors = [mons[0]]
    state.monitorsChanged.emit()
    assert set(page.tiles) == {D1}
    assert D2 not in page.grabber.targets_log[-1]


def test_show_hide_starts_stops(monkeypatch, mons):
    page, _ = make(monkeypatch, mons)
    page.show()
    assert page.grabber.starts >= 1
    page.hide()
    assert page.grabber.stops >= 1


def test_no_monitors(monkeypatch):
    page, _ = make(monkeypatch, [])
    page.show()
    assert page.tiles == {}
    assert page.empty_label.isVisibleTo(page)


def test_failed_shows_message(monkeypatch, mons):
    page, _ = make(monkeypatch, mons)
    page.grabber.failed.emit("boom")
    assert "boom" in page.status.text()


def test_tiles_survive_show_hide(monkeypatch, mons):
    page, state = make(monkeypatch, mons)
    page.show()
    tile = page.tiles[D1]
    page.grabber.frame.emit(D1, QImage(64, 36, QImage.Format.Format_RGB32))
    page.hide()
    page.show()
    assert page.tiles[D1] is tile and tile.has_frame is True
    state.monitors = [mons[0]]
    state.monitorsChanged.emit()
    assert D2 not in page.tiles


def test_release_outside_tile_does_not_open(monkeypatch, mons):
    page, _ = make(monkeypatch, mons)
    got = []
    page.monitorOpened.connect(got.append)
    tile = page.tiles[D1]
    tile.resize(200, 150)
    QTest.mouseClick(tile, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                     QPoint(500, 500))
    assert got == []
