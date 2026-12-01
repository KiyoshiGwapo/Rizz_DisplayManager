"""Tests for the cursor clip wrappers. Patch user32; nothing here moves the real cursor."""
from ctypes import wintypes as wt
from unittest import mock

import sys

import pytest

if sys.platform != "win32":
    pytest.skip("Windows only", allow_module_level=True)

from displaymanager.services.windows import input as winput
from displaymanager.services.windows import native as n


def test_clip_cursor_builds_rect_from_origin_and_size(monkeypatch):
    seen = {}

    def fake_clip(ptr):
        seen["rect"] = (ptr._obj.left, ptr._obj.top, ptr._obj.right, ptr._obj.bottom)
        return 1

    monkeypatch.setattr(n.user32, "ClipCursor", fake_clip)
    winput.clip_cursor(-1920, 100, 1920, 1080)
    assert seen["rect"] == (-1920, 100, 0, 1180)


def test_clip_cursor_raises_winerror_on_failure(monkeypatch):
    monkeypatch.setattr(n.user32, "ClipCursor", lambda ptr: 0)
    with mock.patch.object(winput.ctypes, "get_last_error", return_value=5):
        with pytest.raises(OSError):
            winput.clip_cursor(0, 0, 100, 100)


def test_unclip_cursor_passes_null(monkeypatch):
    calls = []
    monkeypatch.setattr(n.user32, "ClipCursor", lambda ptr: calls.append(ptr) or 1)
    winput.unclip_cursor()
    assert calls == [None]


def test_unclip_cursor_never_raises(monkeypatch):
    def boom(ptr):
        raise OSError("boom")
    monkeypatch.setattr(n.user32, "ClipCursor", boom)
    winput.unclip_cursor()  # must not raise


def test_input_has_no_injection_functions():
    for name in ("move_abs", "button", "wheel", "release_all", "normalize_abs",
                 "physical_down", "release_capture", "virtual_screen"):
        assert not hasattr(winput, name)
