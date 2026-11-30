"""Tests for ScreenGrabber. Needs a real display (uses mss)."""
from __future__ import annotations

from PySide6.QtCore import QCoreApplication, QEventLoop, QTimer
from PySide6.QtGui import QGuiApplication, QImage

from displaymanager.services.capture_service import ScreenGrabber


def _app():
    app = QGuiApplication.instance()
    if app is None:
        app = QGuiApplication([])
    return app


def _primary_rect():
    s = _app().primaryScreen()
    g, r = s.geometry(), s.devicePixelRatio()
    return g.x(), g.y(), int(g.width() * r), int(g.height() * r)


def _wait(grabber, ms):
    got = []
    grabber.frame.connect(got.append)
    loop = QEventLoop()
    grabber.frame.connect(lambda _i: loop.quit())
    QTimer.singleShot(ms, loop.quit)
    loop.exec()
    return got


def test_grabber_emits_frame():
    _app()
    g = ScreenGrabber()
    g.set_target(*_primary_rect())
    g.start()
    assert g.running
    try:
        got = _wait(g, 3000)
    finally:
        g.stop()
    assert got and isinstance(got[0], QImage) and got[0].width() > 0
    assert max(got[0].width(), got[0].height()) <= 1280


def test_stop_stops_frames():
    _app()
    g = ScreenGrabber()
    g.set_target(*_primary_rect())
    g.start()
    _wait(g, 3000)
    g.stop()
    assert not g.running
    got = []
    g.frame.connect(got.append)
    loop = QEventLoop()
    QTimer.singleShot(400, loop.quit)
    loop.exec()
    QCoreApplication.processEvents()
    assert got == []
