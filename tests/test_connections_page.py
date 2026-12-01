"""ConnectionsPage + main-window wiring tests (offscreen Qt, fake service)."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from unittest.mock import MagicMock

import pytest

from displaymanager.models.display import Capabilities, Monitor, VideoMode
from displaymanager.pages import connections_page as cp
from displaymanager.pages.connections_page import ConnectionsPage
from displaymanager.state import AppState
from displaymanager.ui.sidebar import NAV_ITEMS

D1, D2 = "\\.\DISPLAY1", "\\.\DISPLAY2"


def internal(**kw):
    return Monitor(D1, "id1", "Laptop", connection="Internal", primary=True, width=1920, height=1080, **kw)


def hdmi(active=True, connected=True):
    return Monitor(D2, "id2", "TV", connection="HDMI", connected=connected, active=active,
                   x=1920, width=1920, height=1080, refresh=60)


class FakeService:
    def __init__(self, mons, caps=None):
        self.mons = list(mons)
        self.capabilities = caps or Capabilities()
        self.redetect = MagicMock()
        self.set_safe_mode = MagicMock()

    def detect(self):
        return list(self.mons)

    def supported_modes(self, mon):
        return [VideoMode(1920, 1080, 60)]


def make(mons, caps=None):
    svc = FakeService(mons, caps)
    state = AppState(svc, MagicMock(theme="dark"))
    state.refresh(reset_pending=True)
    return ConnectionsPage(state), state, svc


def test_tv_off_shows_mode_buttons():
    page, state, _ = make([internal(), hdmi(active=False)])
    assert set(page.fix_buttons) == {"duplicate", "extend", "only"}
    assert page.status_title.text().startswith("Your TV is plugged in")
    got = []
    page.modeRequested.connect(lambda k, d: got.append((k, d)))
    assert page.fix_buttons["extend"].text() == "Use TV as second screen"
    page.fix_buttons["extend"].click()
    assert got == [("extend", D2)]


def test_no_external_shows_checklist_and_redetect():
    page, state, svc = make([internal()])
    page.fix_buttons["redetect"].click()
    svc.redetect.assert_called_once()


def test_no_signal_toggle_switches_to_safe():
    page, state, _ = make([internal(), hdmi()])
    assert "safe" not in page.fix_buttons
    page.no_signal_btn.setChecked(True)
    assert "safe" in page.fix_buttons
    got = []
    page.modeRequested.connect(lambda k, d: got.append((k, d)))
    page.fix_buttons["safe"].click()
    assert got == [("safe", D2)]


def test_rows_rebuild_on_monitors_changed():
    page, state, svc = make([internal()])
    assert len(page.rows) == 1
    svc.mons.append(hdmi())
    state.refresh(reset_pending=True)
    assert len(page.rows) == 2


def test_new_screen_banner():
    page, state, svc = make([internal()])
    svc.mons.append(hdmi())
    state.refresh(reset_pending=True)
    assert page.status_title.text().startswith("New screen found: HDMI.")


def test_read_only_hides_display_fixes():
    page, state, _ = make([internal(), hdmi()], Capabilities(can_apply=False, reason="Read only here."))
    assert not {"duplicate", "extend", "only", "safe"} & set(page.fix_buttons)
    assert "Read only here." in page.status_detail.text()


def test_cast_fallback_message(monkeypatch):
    page, state, _ = make([internal()])
    monkeypatch.setattr(cp.system_links, "open_cast_settings", lambda: False)
    msgs = []
    state.message.connect(msgs.append)
    page._run_fix("cast")
    assert "Open your system's Cast settings." in msgs


def test_main_window_safe_kind_uses_safe_applier(monkeypatch):
    from displaymanager.ui.main_window import MainWindow
    svc = FakeService([internal(), hdmi()])
    state = AppState(svc, MagicMock(theme="dark"))
    win = MainWindow(state)
    monkeypatch.setattr(win, "_confirm", lambda *a: True)
    run = MagicMock(return_value=True)
    win.applier.run = run
    win.connections.clear_no_signal = MagicMock()
    win.request_mode("safe", D2)
    run.assert_called_once()
    run.call_args[0][0]()
    svc.set_safe_mode.assert_called_once_with(D2)
    win.connections.clear_no_signal.assert_called_once()
    win._timer.stop()


def test_sidebar_indices():
    assert NAV_ITEMS == ["Overview", "Display Settings", "Display Arrangement", "Live Wall",
                         "Remote View", "Connections", "About"]


def test_no_banner_when_hdmi_present_at_startup():
    from displaymanager.ui.main_window import MainWindow
    svc = FakeService([internal(), hdmi()])
    win = MainWindow(AppState(svc, MagicMock(theme="dark")))
    assert not win.connections.status_title.text().startswith("New screen found")
    assert win.connections._newest == []
    win._timer.stop()


def test_safe_hidden_when_no_safe_mode():
    page, state, svc = make([internal(), hdmi()])
    svc.supported_modes = lambda mon: [VideoMode(3840, 2160, 30)]
    page.no_signal_btn.setChecked(True)
    assert "safe" not in page.fix_buttons


def test_duplicate_row_shows_same_picture_and_working():
    src = internal()
    src.active = True
    src.mirrors = ("HDMI",)
    page, _, _ = make([src])
    assert page.diagnosis.state.value == "working"
    subs = [lbl.text() for r in page.rows for lbl in r.findChildren(cp.QLabel)]
    assert any("Same picture on: HDMI" in t for t in subs)
    assert page.no_signal_btn.isVisibleTo(page)
