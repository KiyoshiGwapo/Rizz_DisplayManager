"""RemoteViewWidget capture-mode tests (offscreen Qt, winput and hotkey patched)."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QEvent, QObject, QPointF, Qt, Signal
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QApplication

from displaymanager.ui.widgets import remote_view_widget as rvw


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


class FakeHotkey(QObject):
    triggered = Signal()
    ok = True
    instances = []

    def __init__(self, *a, **k):
        super().__init__()
        self.registered = False
        self.unregistered = 0
        FakeHotkey.instances.append(self)

    def register(self):
        self.registered = self.ok
        return self.ok

    def unregister(self):
        self.registered = False
        self.unregistered += 1


class Rec:
    """Fake winput recording calls; .fail holds names of functions that raise OSError."""

    def __init__(self):
        self.log = []
        self.fail = set()
        self.pos = (5, 5)

    def _do(self, name, *args):
        self.log.append((name, *args))
        if name in self.fail:
            raise OSError(name)

    def get_cursor_pos(self):
        if "get_cursor_pos" in self.fail:
            raise OSError("get")
        return self.pos

    def set_cursor_pos(self, x, y):
        self._do("set", x, y)

    def clip_cursor(self, x, y, w, h):
        self._do("clip", x, y, w, h)

    def unclip_cursor(self):
        self._do("unclip")

    def count(self, name):
        return sum(1 for c in self.log if c[0] == name)


@pytest.fixture
def rec(monkeypatch):
    r = Rec()
    FakeHotkey.ok = True
    FakeHotkey.instances = []
    monkeypatch.setattr(rvw, "winput", r)
    monkeypatch.setattr(rvw, "GlobalHotkey", FakeHotkey)
    return r


@pytest.fixture
def widget(app, rec):
    w = rvw.RemoteViewWidget()
    w.setMinimumSize(0, 0)
    w.resize(200, 100)
    w.set_monitor_rect(1000, -500, 200, 100)
    yield w
    w.end_control()


def _press(x, y, button=Qt.MouseButton.LeftButton):
    return QMouseEvent(QEvent.Type.MouseButtonPress, QPointF(x, y), QPointF(x, y), button, button,
                       Qt.KeyboardModifier.NoModifier)


def test_begin_control_button_goes_to_centre_and_clips(widget, rec):
    seen = []
    widget.controlChanged.connect(seen.append)
    assert widget.begin_control() is True
    assert widget.controlling and seen == [True]
    assert rec.log == [("set", 1100, -450), ("clip", 1000, -500, 200, 100)]
    assert FakeHotkey.instances[0].registered
    assert widget._control_timer.isActive()


def test_begin_control_twice_is_noop(widget, rec):
    widget.begin_control()
    n = len(rec.log)
    assert widget.begin_control() is True
    assert len(rec.log) == n and len(FakeHotkey.instances) == 1


def test_begin_control_empty_rect_refused(widget, rec):
    widget.clear()
    assert widget.begin_control() is False
    assert rec.log == [] and not FakeHotkey.instances


def test_preview_click_enters_at_mapped_point(widget, rec):
    widget.mousePressEvent(_press(50, 20))
    assert widget.controlling
    assert rec.log[0] == ("set", 1050, -480)
    assert rec.log[1] == ("clip", 1000, -500, 200, 100)


def test_right_click_does_not_enter(widget, rec):
    widget.mousePressEvent(_press(50, 20, Qt.MouseButton.RightButton))
    assert not widget.controlling and rec.log == []


def test_letterbox_click_ignored(widget, rec):
    widget.set_monitor_rect(0, 0, 100, 100)     # square in 200x100 box -> side bars
    widget.mousePressEvent(_press(5, 50))
    assert not widget.controlling and rec.log == []


def test_click_ignored_while_controlling(widget, rec):
    widget.begin_control()
    n = len(rec.log)
    widget.mousePressEvent(_press(10, 10))
    assert len(rec.log) == n


def test_hotkey_failure_does_not_enter(widget, rec):
    FakeHotkey.ok = False
    seen = []
    widget.controlChanged.connect(seen.append)
    assert widget.begin_control() is False
    assert not widget.controlling and widget.hotkey_ok is False and seen == []
    assert rec.log == []
    assert not widget._control_timer.isActive()


def test_clip_failure_cleans_up(widget, rec):
    rec.fail.add("clip")
    assert widget.begin_control() is False
    assert not widget.controlling
    assert rec.count("unclip") == 1
    assert rec.log[-1] == ("set", 5, 5)        # cursor restored
    assert FakeHotkey.instances[0].unregistered == 1


def test_set_cursor_failure_cleans_up(widget, rec):
    rec.fail.add("set")
    assert widget.begin_control() is False
    assert not widget.controlling and not widget._control_timer.isActive()
    assert FakeHotkey.instances[0].unregistered == 1


def _assert_exited_once(widget, rec, seen):
    assert not widget.controlling
    assert seen == [False]
    assert rec.count("unclip") == 1
    assert rec.log.count(("set", 5, 5)) == 1
    assert FakeHotkey.instances[0].unregistered == 1
    assert not widget._control_timer.isActive()


def _enter(widget):
    widget.begin_control()
    seen = []
    widget.controlChanged.connect(seen.append)
    return seen


def test_end_control(widget, rec):
    seen = _enter(widget)
    widget.end_control()
    widget.end_control()        # second call is a no-op
    _assert_exited_once(widget, rec, seen)


def test_hotkey_trigger_ends_control(widget, rec):
    seen = _enter(widget)
    FakeHotkey.instances[0].triggered.emit()
    _assert_exited_once(widget, rec, seen)


def test_hide_ends_control(widget, rec):
    widget.show()
    seen = _enter(widget)
    widget.hide()
    _assert_exited_once(widget, rec, seen)
    assert not widget._track_timer.isActive()


def test_close_ends_control(widget, rec):
    seen = _enter(widget)
    widget.close()
    _assert_exited_once(widget, rec, seen)


def test_end_control_never_raises_when_winput_raises(widget, rec):
    seen = _enter(widget)
    rec.fail.update({"unclip", "set"})
    widget.end_control()
    assert not widget.controlling and seen == [False]
    assert rec.count("unclip") == 1


def test_end_control_idle_is_noop(widget, rec):
    seen = []
    widget.controlChanged.connect(seen.append)
    widget.end_control()
    assert rec.log == [] and seen == []


def test_timer_tick_reclips(widget, rec):
    widget.begin_control()
    rec.log.clear()
    widget._on_control_tick()
    assert rec.log == [("clip", 1000, -500, 200, 100)]
    rec.fail.add("clip")
    widget._on_control_tick()       # OSError ignored
    assert widget.controlling


def test_tick_after_end_does_nothing(widget, rec):
    widget.begin_control()
    widget.end_control()
    rec.log.clear()
    widget._on_control_tick()
    assert rec.log == []


def test_overlay_position_mapping_and_outside(widget, rec):
    rec.pos = (1100, -450)          # centre of monitor
    widget._poll_cursor()
    assert widget._cursor_pos == (1100, -450)
    rec.pos = (0, 0)                # outside
    widget._poll_cursor()
    assert widget._cursor_pos is None


def test_overlay_repaints_only_on_change(widget, rec, monkeypatch):
    calls = []
    monkeypatch.setattr(widget, "update", lambda *a: calls.append(1))
    rec.pos = (1010, -490)
    widget._poll_cursor()
    widget._poll_cursor()
    assert len(calls) == 1


def test_poll_survives_get_cursor_error(widget, rec):
    rec.fail.add("get_cursor_pos")
    widget._poll_cursor()           # no raise


def test_tracking_timer_follows_visibility(widget, rec):
    widget.show()
    assert widget._track_timer.isActive()
    widget.hide()
    assert not widget._track_timer.isActive()


def test_paint_with_overlay_does_not_crash(widget, rec):
    from PySide6.QtGui import QColor, QImage
    img = QImage(200, 100, QImage.Format.Format_RGB32)
    img.fill(QColor("red"))
    widget.set_frame(img)
    rec.pos = (1100, -450)
    widget._poll_cursor()
    out = widget.grab().toImage()
    assert not out.isNull()
