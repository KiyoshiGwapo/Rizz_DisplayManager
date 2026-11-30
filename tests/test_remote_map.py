"""Tests for the Remote View coordinate mapping (pure maths, no Qt or Windows calls)."""
from __future__ import annotations

import pytest

from displaymanager.utils.remote_map import fit_rect, monitor_to_widget, widget_to_monitor


def test_fit_wide_in_square_box():
    x, y, w, h = fit_rect(1920, 1080, 400, 400)
    assert x == pytest.approx(0)
    assert w == pytest.approx(400)
    assert h == pytest.approx(225)
    assert y == pytest.approx(87.5)


def test_center_maps_to_monitor_center():
    result = widget_to_monitor(480, 270, 960, 540, 1920, 0, 1920, 1080)
    assert result == (2880, 540)


def test_letterbox_bar_returns_none():
    # 1920x1080 in a 400x400 box: image occupies y 87.5..312.5, so y=10 is a bar.
    assert widget_to_monitor(200, 10, 400, 400, 0, 0, 1920, 1080) is None


def test_negative_origin():
    # Monitor sits left of and above the primary: top-left of the image is its origin.
    result = widget_to_monitor(0, 0, 960, 540, -1920, -200, 1920, 1080)
    assert result == (-1920, -200)


def test_portrait_monitor():
    # Portrait 1080x1920 in a 400x400 box: image is 225 wide, centred horizontally.
    assert widget_to_monitor(200, 200, 400, 400, 0, 0, 1080, 1920) == (540, 960)
    assert widget_to_monitor(10, 200, 400, 400, 0, 0, 1080, 1920) is None


def test_monitor_to_widget_center():
    # Inverse of test_center_maps_to_monitor_center.
    assert monitor_to_widget(2880, 540, 960, 540, 1920, 0, 1920, 1080) == pytest.approx((480, 270))


def test_monitor_to_widget_origin_is_image_top_left():
    # 1920x1080 in a 400x400 box: image top-left is (0, 87.5).
    x, y = monitor_to_widget(0, 0, 400, 400, 0, 0, 1920, 1080)
    assert x == pytest.approx(0)
    assert y == pytest.approx(87.5)


def test_monitor_to_widget_outside_monitor_returns_none():
    assert monitor_to_widget(1920, 0, 960, 540, 0, 0, 1920, 1080) is None  # right edge is exclusive
    assert monitor_to_widget(-1, 0, 960, 540, 0, 0, 1920, 1080) is None
    assert monitor_to_widget(0, 1080, 960, 540, 0, 0, 1920, 1080) is None


def test_monitor_to_widget_negative_origin():
    x, y = monitor_to_widget(-1920, -200, 960, 540, -1920, -200, 1920, 1080)
    assert (x, y) == pytest.approx((0, 0))


def test_monitor_to_widget_portrait():
    # Portrait 1080x1920 in a 400x400 box: image is 225 wide, centred horizontally.
    x, y = monitor_to_widget(540, 960, 400, 400, 0, 0, 1080, 1920)
    assert x == pytest.approx(200)
    assert y == pytest.approx(200)


@pytest.mark.parametrize("mon", [
    (0, 0, 1920, 1080),
    (-1920, -200, 1920, 1080),
    (1920, 0, 1080, 1920),      # portrait to the right of the primary
    (-2560, 300, 2560, 1440),
])
@pytest.mark.parametrize("box", [(400, 400), (960, 540), (300, 500)])
def test_round_trip_monitor_widget_monitor(mon, box):
    mx, my, mw, mh = mon
    bw, bh = box
    for fx, fy in [(0.0, 0.0), (0.25, 0.4), (0.5, 0.5), (0.8, 0.13), (0.999, 0.999)]:
        px = mx + int(fx * mw)
        py = my + int(fy * mh)
        widget = monitor_to_widget(px, py, bw, bh, mx, my, mw, mh)
        assert widget is not None
        back = widget_to_monitor(widget[0], widget[1], bw, bh, mx, my, mw, mh)
        assert back is not None
        # widget_to_monitor truncates, so allow one monitor pixel of float slack.
        assert abs(back[0] - px) <= 1
        assert abs(back[1] - py) <= 1


def test_round_trip_widget_monitor_widget_center_exact():
    widget = (480.0, 270.0)
    mon = widget_to_monitor(widget[0], widget[1], 960, 540, 1920, 0, 1920, 1080)
    back = monitor_to_widget(mon[0], mon[1], 960, 540, 1920, 0, 1920, 1080)
    assert back == pytest.approx(widget, abs=2.0)
