"""Failure-path tests: logging, excepthooks, settings, capture, display service, control cleanup."""
from __future__ import annotations

import logging
import sys
import threading
from unittest.mock import MagicMock, patch

import pytest
from PySide6.QtCore import QEventLoop, QSettings, QTimer

from displaymanager.models.display import Monitor
from displaymanager.services import capture_service
from displaymanager.services.capture_service import ScreenGrabber
from displaymanager.services.display_service import Snapshot
from displaymanager.services.errors import DisplayError
from displaymanager.state import AppState
from displaymanager.ui import safe_apply
from displaymanager.ui.widgets.remote_view_widget import RemoteViewWidget
from displaymanager.utils import logging_setup
from displaymanager.utils.settings import AppSettings

if sys.platform == "win32":
    from displaymanager.services.windows.backend import WindowsDisplayService

win_only = pytest.mark.skipif(sys.platform != "win32", reason="Windows only")

RVW = "displaymanager.ui.widgets.remote_view_widget"
DS = "displaymanager.services.windows.backend"


# ------------------------------------------------------------------ logging
def test_setup_logging_writes_file(tmp_path):
    path = logging_setup.setup_logging(tmp_path)
    assert path == tmp_path / "displaymanager.log"
    logging.getLogger("displaymanager.x").warning("hello")
    for h in logging_setup.LOG.handlers:
        h.flush()
    assert "hello" in path.read_text(encoding="utf-8")
    logging_setup.setup_logging(tmp_path)          # idempotent: no duplicate handlers
    assert len(logging_setup.LOG.handlers) == 2
    for h in list(logging_setup.LOG.handlers):     # release the file so tmp_path can be removed
        logging_setup.LOG.removeHandler(h)
        h.close()


def test_setup_logging_survives_unwritable_dir(tmp_path):
    blocker = tmp_path / "file"
    blocker.write_text("x")
    assert logging_setup.setup_logging(blocker / "sub") is None   # console only, no raise


def test_excepthooks_log_and_show_once(monkeypatch):
    shown = []
    old_sys, old_thr = sys.excepthook, threading.excepthook
    monkeypatch.setattr(logging_setup, "_last_dialog", 0.0)
    try:
        logging_setup.install_excepthooks(show=lambda t, m: shown.append((t, m)))
        try:
            raise ValueError("boom")
        except ValueError:
            sys.excepthook(*sys.exc_info())
            sys.excepthook(*sys.exc_info())      # within cooldown: logged, not shown again
        assert len(shown) == 1 and "boom" in shown[0][1]

        monkeypatch.setattr(logging_setup, "_last_dialog", 0.0)
        t = threading.Thread(target=lambda: 1 / 0, name="w")
        t.start()
        t.join()
        assert len(shown) == 2 and "ZeroDivisionError" in shown[1][1]
    finally:
        sys.excepthook, threading.excepthook = old_sys, old_thr


def test_report_exception_never_raises(monkeypatch):
    def bad(_t, _m):
        raise RuntimeError("dialog failed")
    monkeypatch.setattr(logging_setup, "_last_dialog", 0.0)
    logging_setup.report_exception(ValueError, ValueError("x"), None, show=bad)


# ----------------------------------------------------------------- settings
def test_settings_corrupt_values_fall_back():
    s = AppSettings()
    s._s = MagicMock()
    s._s.status.return_value = QSettings.Status.NoError
    s._s.value.side_effect = lambda k, d=None: {"theme": "neon", "countdown": "abc"}[k]
    assert s.theme == "dark"
    assert s.countdown == 15
    s._s.value.side_effect = RuntimeError("store gone")
    assert s.theme == "dark"


def test_settings_write_failure_is_not_fatal():
    s = AppSettings()
    s._s = MagicMock()
    s._s.setValue.side_effect = OSError("read-only")
    s.theme = "light"          # must not raise
    s.countdown = 20


# ------------------------------------------------------------------ capture
def _wait(cond, ms=4000):
    loop = QEventLoop()
    timer = QTimer()
    timer.timeout.connect(lambda: loop.quit() if cond() else None)
    timer.start(20)
    QTimer.singleShot(ms, loop.quit)
    loop.exec()
    timer.stop()


def test_capture_start_failure_reports_error():
    fake = MagicMock()
    fake.mss.side_effect = OSError("no display")
    with patch.dict(sys.modules, {"mss": fake}):
        g = ScreenGrabber()
        errors = []
        g.failed.connect(errors.append)
        g.set_target(0, 0, 100, 100)
        g.start()
        _wait(lambda: bool(errors))
    assert errors and "could not start" in errors[0]
    assert not g.running


def test_capture_repeated_grab_failures_stop_worker(monkeypatch):
    monkeypatch.setattr(capture_service, "MAX_FAILURES", 3)
    sct = MagicMock()
    sct.__enter__.return_value = sct
    sct.grab.side_effect = OSError("screen gone")
    fake = MagicMock()
    fake.mss.return_value = sct
    with patch.dict(sys.modules, {"mss": fake}):
        g = ScreenGrabber()
        errors = []
        g.failed.connect(errors.append)
        g.set_target(0, 0, 100, 100)
        g.start()
        _wait(lambda: bool(errors))
    assert errors and "stopped" in errors[0]
    assert not g.running           # freed so the page can restart it


# ----------------------------------------------------------- display service
@win_only
def test_detect_survives_current_mode_failure():
    from displaymanager.services.windows import gdi
    out = gdi.AdapterOutput(r"\\.\DISPLAY1", "gpu", True, True, True, "Generic", "path")
    with patch(f"{DS}.displayconfig.query_target_names", side_effect=OSError), \
         patch(f"{DS}.gdi.enum_outputs", return_value=[out]), \
         patch(f"{DS}.gdi.current_mode", side_effect=OSError("x")):
        mons = WindowsDisplayService().detect()
    assert len(mons) == 1 and not mons[0].active


@win_only
def test_detect_enum_failure_is_display_error():
    with patch(f"{DS}.displayconfig.query_target_names", return_value=({}, {})), \
         patch(f"{DS}.gdi.enum_outputs", side_effect=OSError("x")):
        with pytest.raises(DisplayError):
            WindowsDisplayService().detect()


@win_only
def test_supported_modes_failure_is_display_error():
    mon = Monitor(device_name=r"\\.\DISPLAY1", monitor_id="a", name="m")
    with patch(f"{DS}.gdi.list_modes", side_effect=OSError("x")):
        with pytest.raises(DisplayError):
            WindowsDisplayService().supported_modes(mon)


@win_only
def test_restore_falls_back_when_displayconfig_raises_oserror():
    svc = WindowsDisplayService()
    snap = Snapshot(config=object(), layout=MagicMock())
    snap.layout.copy.return_value = MagicMock(configs={})
    with patch(f"{DS}.displayconfig.restore", side_effect=OSError("bad")), \
         patch(f"{DS}.time.sleep"), \
         patch.object(svc, "detect", return_value=[]), \
         patch.object(svc, "apply_layout") as apply:
        svc.restore(snap)
    apply.assert_called_once()


@win_only
def test_restore_wraps_unexpected_gdi_error():
    svc = WindowsDisplayService()
    snap = Snapshot(config=None, layout=MagicMock())
    snap.layout.copy.return_value = MagicMock(configs={})
    with patch.object(svc, "detect", return_value=[]), \
         patch.object(svc, "apply_layout", side_effect=OSError("driver")):
        with pytest.raises(DisplayError, match="Could not restore"):
            svc.restore(snap)


# -------------------------------------------------------------------- state
def test_state_refresh_never_raises_from_timer():
    svc = MagicMock()
    svc.detect.return_value = [Monitor(device_name=r"\\.\DISPLAY1", monitor_id="a", name="m")]
    st = AppState(svc, MagicMock(theme="dark"))
    msgs = []
    st.message.connect(msgs.append)
    with patch("displaymanager.state.Layout.from_monitors", side_effect=KeyError("x")):
        st.refresh(reset_pending=True)       # must not raise
    assert msgs and "Could not update" in msgs[0]


def test_state_refresh_empty_monitor_list():
    svc = MagicMock()
    svc.detect.return_value = []
    st = AppState(svc, MagicMock(theme="dark"))
    st.refresh(reset_pending=True)
    assert st.selected == "" and st.mode_label == "No active display"


# --------------------------------------------------------------- safe apply
def test_safe_applier_snapshot_unexpected_error_shows_message():
    svc = MagicMock()
    svc.snapshot.side_effect = OSError("win32")
    st = MagicMock(service=svc)
    with patch.object(safe_apply.QMessageBox, "warning") as warn:
        assert safe_apply.SafeApplier(st, None).run(lambda: None) is False
    warn.assert_called_once()
    assert st.busy is False


def test_safe_applier_action_failure_restores():
    svc = MagicMock()
    st = MagicMock(service=svc)

    def action():
        raise DisplayError("nope")
    with patch.object(safe_apply.QMessageBox, "warning") as warn:
        assert safe_apply.SafeApplier(st, None).run(action) is False
    svc.restore.assert_called_once()
    warn.assert_called_once()


# ------------------------------------------------------------ control mode
def _widget():
    w = RemoteViewWidget()
    w.set_monitor_rect(100, 100, 800, 600)
    return w


def test_begin_control_unexpected_error_cleans_up():
    w = _widget()
    hk = MagicMock()
    hk.register.return_value = True
    with patch(f"{RVW}.GlobalHotkey", return_value=hk), patch(f"{RVW}.winput") as wi:
        wi.get_cursor_pos.return_value = (5, 5)
        wi.clip_cursor.side_effect = ValueError("weird ctypes error")
        assert w.begin_control() is False
        hk.unregister.assert_called_once()
        wi.unclip_cursor.assert_called()
        assert not w.controlling


def test_end_control_signals_even_if_cleanup_raises():
    w = _widget()
    hk = MagicMock()
    hk.register.return_value = True
    seen = []
    with patch(f"{RVW}.GlobalHotkey", return_value=hk), patch(f"{RVW}.winput") as wi:
        wi.get_cursor_pos.return_value = (5, 5)
        assert w.begin_control()
        w.controlChanged.connect(seen.append)
        with patch.object(w, "_cleanup", side_effect=RuntimeError("x")):
            w.end_control()
    assert seen == [False] and not w.controlling
    w._control_timer.stop()
    w._track_timer.stop()


def test_control_tick_survives_non_oserror():
    w = _widget()
    w._controlling = True
    with patch(f"{RVW}.winput") as wi:
        wi.clip_cursor.side_effect = ValueError("x")
        wi.get_cursor_pos.return_value = (0, 0)
        w._on_control_tick()
    w._controlling = False


def test_capture_failure_on_page_releases_control():
    from displaymanager.pages.remote_view_page import RemoteViewPage
    st = MagicMock()
    st.active = []
    st.monitor.return_value = None
    page = RemoteViewPage(st)
    with patch.object(page.view, "end_control") as end:
        page._on_capture_failed("Screen capture stopped: x")
    end.assert_called_once()
    assert "stopped" in page.warning.text()


def test_safe_applier_read_only_shows_one_warning_before_snapshot():
    from displaymanager.models.display import Capabilities
    svc = MagicMock()
    svc.capabilities = Capabilities(False, False, False, "Wayland says no")
    st = MagicMock(service=svc)
    with patch.object(safe_apply.QMessageBox, "warning") as warn:
        assert safe_apply.SafeApplier(st, None).run(lambda: None) is False
    warn.assert_called_once()
    assert warn.call_args.args[1:] == ("Can't change displays", "Wayland says no")
    svc.snapshot.assert_not_called()
    svc.restore.assert_not_called()


# ------------------------------------------- Duplicate mode: mirrored child monitors
@win_only
def test_enum_outputs_collects_active_mirror_children():
    from displaymanager.services.windows import gdi, native as n
    ACTIVE = n.DISPLAY_DEVICE_ACTIVE

    def fake(device, idx, ptr, flags):
        dd = ptr._obj if hasattr(ptr, "_obj") else ptr
        if device is None:
            if idx > 0:
                return 0
            dd.DeviceName, dd.DeviceString = r"\.\DISPLAY1", "gpu"
            dd.StateFlags = n.DISPLAY_DEVICE_ATTACHED_TO_DESKTOP | n.DISPLAY_DEVICE_PRIMARY_DEVICE
            return 1
        kids = {0: ("Panel", r"\?\panel", ACTIVE), 1: ("TV", r"\?\tv", ACTIVE),
                2: ("Off", r"\?\off", 0)}
        if idx not in kids:
            return 0
        dd.DeviceString, dd.DeviceID, dd.StateFlags = kids[idx]
        return 1

    fake_user32 = MagicMock()
    fake_user32.EnumDisplayDevicesW.side_effect = fake
    with patch.object(n, "user32", fake_user32), patch.object(n, "byref", lambda o: o):
        outs = gdi.enum_outputs()
    assert len(outs) == 1
    assert outs[0].monitor_path == r"\?\panel"
    assert outs[0].mirror_paths == [r"\?\tv"]


@win_only
def test_detect_fills_mirrors_from_target_technology():
    from displaymanager.services.windows import gdi
    from displaymanager.services.windows.displayconfig import TargetInfo
    out = gdi.AdapterOutput(r"\.\DISPLAY1", "gpu", True, True, True, "Generic", r"\?\panel",
                            [r"\?\tv", r"\?\unknown"])
    dm = MagicMock(dmPelsWidth=1920, dmPelsHeight=1080, dmDisplayFrequency=60,
                   dmDisplayOrientation=0)
    by_path = {r"\?\panel": MagicMock(friendly="Panel", technology="Internal"),
               r"\?\tv": MagicMock(friendly="TV", technology="HDMI")}
    with patch(f"{DS}.displayconfig.query_target_names", return_value=(by_path, {})), \
         patch(f"{DS}.gdi.enum_outputs", return_value=[out]), \
         patch(f"{DS}.gdi.current_mode", return_value=dm):
        mons = WindowsDisplayService().detect()
    assert mons[0].mirrors == ("HDMI", "")
    assert mons[0].signature() != Monitor(**{**mons[0].__dict__, "mirrors": ()}).signature()
