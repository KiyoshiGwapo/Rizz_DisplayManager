"""Tests for MultiGrabber. mss is faked: no real screen grabs."""
from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import mss
from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtGui import QImage

from displaymanager.services.capture_service import MultiGrabber


class _Shot:
    def __init__(self, w, h):
        self.bgra = b"\x00" * w * h * 4
        self.width = w
        self.height = h


class _FakeMss:
    fail_left: set = set()

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def grab(self, mon):
        if mon["left"] in self.fail_left:
            raise RuntimeError("boom")
        return _Shot(mon["width"], mon["height"])


def _patch(monkeypatch, fail_left=()):
    _FakeMss.fail_left = set(fail_left)
    monkeypatch.setattr(mss, "mss", lambda: _FakeMss())


def _collect(g, want, ms=3000):
    seen: dict[str, QImage] = {}
    loop = QEventLoop()

    def on_frame(dev, img):
        seen[dev] = img
        if want <= set(seen):
            loop.quit()

    g.frame.connect(on_frame)
    QTimer.singleShot(ms, loop.quit)
    loop.exec()
    return seen


def test_set_targets_copies_and_filters():
    g = MultiGrabber()
    src = {"A": (0, 0, 100, 100), "B": (0, 0, 0, 50)}
    g.set_targets(src)
    assert g.targets() == {"A": (0, 0, 100, 100)}
    src["C"] = (0, 0, 5, 5)
    assert g.targets() == {"A": (0, 0, 100, 100)}
    g.targets()["Z"] = (1, 1, 1, 1)
    assert "Z" not in g.targets()


def test_targets_replaced():
    g = MultiGrabber()
    g.set_targets({"A": (0, 0, 100, 100)})
    g.set_targets({"B": (10, 0, 50, 50)})
    assert g.targets() == {"B": (10, 0, 50, 50)}


def test_stop_when_not_started_is_safe():
    g = MultiGrabber()
    g.stop()
    assert g.running is False


def test_worker_emits_per_device(monkeypatch):
    _patch(monkeypatch)
    g = MultiGrabber()
    g.set_targets({"A": (0, 0, 100, 80), "B": (200, 0, 1920, 1080)})
    g.start()
    assert g.running
    try:
        seen = _collect(g, {"A", "B"})
    finally:
        g.stop()
    assert set(seen) == {"A", "B"}
    assert (seen["A"].width(), seen["A"].height()) == (100, 80)
    assert max(seen["B"].width(), seen["B"].height()) <= 640
    assert g.running is False


def test_partial_failure_keeps_going(monkeypatch):
    _patch(monkeypatch, fail_left={200})
    g = MultiGrabber()
    g.set_targets({"A": (0, 0, 100, 80), "B": (200, 0, 100, 80)})
    failed = []
    g.failed.connect(failed.append)
    g.start()
    try:
        seen = _collect(g, {"A"}, 1000)
        loop = QEventLoop()
        QTimer.singleShot(1000, loop.quit)
        loop.exec()
    finally:
        g.stop()
    assert "A" in seen and "B" not in seen
    assert failed == []


def test_persistent_failure_logs_once(monkeypatch, caplog):
    import logging
    _patch(monkeypatch, fail_left={200})
    g = MultiGrabber()
    g.set_targets({"A": (0, 0, 100, 80), "B": (200, 0, 100, 80)})
    with caplog.at_level(logging.WARNING, logger="displaymanager.services.capture_service"):
        g.start()
        try:
            loop = QEventLoop()
            QTimer.singleShot(1200, loop.quit)  # ~6 ticks at 5 fps
            loop.exec()
        finally:
            g.stop()
    warns = [r for r in caplog.records if "Grab failed for B" in r.getMessage()]
    assert len(warns) == 1
