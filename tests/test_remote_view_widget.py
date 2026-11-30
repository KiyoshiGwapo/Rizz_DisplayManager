"""RemoteViewWidget painting tests (offscreen Qt)."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication

from displaymanager.ui.widgets.remote_view_widget import RemoteViewWidget


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def _img(w, h):
    img = QImage(w, h, QImage.Format.Format_RGB32)
    img.fill(QColor("red"))
    return img


def test_paint_without_frame_does_not_crash(app):
    w = RemoteViewWidget()
    w.resize(300, 200)
    assert not w.grab().isNull()
    w.clear()
    assert not w.grab().isNull()


def test_paint_with_frame_letterboxed(app):
    w = RemoteViewWidget()
    w.resize(400, 400)
    w.set_monitor_rect(-1920, 0, 1920, 1080)
    assert w.monitor_rect == (-1920, 0, 1920, 1080)
    w.set_frame(_img(1920, 1080))
    out = w.grab().toImage()
    assert QColor(out.pixel(200, 200)).red() > 200      # image area
    assert QColor(out.pixel(200, 20)).red() < 100       # letterbox bar


def test_set_frame_updates_size_hint(app):
    w = RemoteViewWidget()
    before = w.sizeHint()
    w.set_frame(_img(1280, 720))
    after = w.sizeHint()
    assert after != before
    assert after.width() * 720 == after.height() * 1280 or abs(after.width() / after.height() - 16 / 9) < 0.05
