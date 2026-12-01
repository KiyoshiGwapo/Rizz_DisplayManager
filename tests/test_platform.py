"""Platform split: capabilities, base-service validation, factory."""
import sys

import pytest

from displaymanager.models.display import Capabilities, Layout, Monitor, MonitorConfig
from displaymanager.services.display_service import DisplayService, Snapshot, create_display_service
from displaymanager.services.errors import DisplayError


class FakeService(DisplayService):
    def __init__(self):
        super().__init__()
        self.applied = []

    def detect(self):
        return [Monitor(device_name=d, monitor_id=d, name=d, connected=True, active=True,
                        primary=d == "A", width=100, height=100, refresh=60) for d in ("A", "B")]

    def supported_modes(self, monitor):
        return []

    def snapshot(self):
        return Snapshot(None, Layout.from_monitors(self.detect()))

    def restore(self, snap):
        pass

    def set_extend(self):
        pass

    def set_duplicate(self):
        pass

    def redetect(self):
        pass

    def _apply(self, layout):
        self.applied.append(layout)


def _layout(primary="A", **enabled):
    cfgs = {d: MonitorConfig(d, enabled.get(d, True), 0, 0, 100, 100, 60) for d in ("A", "B")}
    return Layout(primary=primary, configs=cfgs)


def test_capabilities_default_all_true():
    c = Capabilities()
    assert c.can_apply and c.can_capture and c.can_control and c.reason == ""


def test_apply_layout_validates_before_backend():
    svc = FakeService()
    with pytest.raises(DisplayError, match="At least one display must stay on."):
        svc.apply_layout(_layout(A=False, B=False))
    with pytest.raises(DisplayError, match="primary"):
        svc.apply_layout(_layout(primary="A", A=False))
    bad = _layout()
    bad.configs["C"] = MonitorConfig("C", True, 0, 0, 100, 100, 60)
    with pytest.raises(DisplayError, match="no longer connected"):
        svc.apply_layout(bad)
    assert svc.applied == []
    svc.apply_layout(_layout())
    assert len(svc.applied) == 1


def test_show_only_builds_single_enabled_layout():
    svc = FakeService()
    svc.show_only("B")
    assert len(svc.applied) == 1
    lay = svc.applied[0]
    assert lay.primary == "B" and lay.configs["B"].enabled and not lay.configs["A"].enabled


@pytest.mark.skipif(sys.platform != "win32", reason="Windows only")
def test_factory_picks_windows_on_win32(monkeypatch):
    from displaymanager.services.windows import backend

    class Sentinel:
        pass
    monkeypatch.setattr(backend, "WindowsDisplayService", Sentinel)
    assert isinstance(create_display_service(), Sentinel)


def test_about_system_line_not_windows_on_linux(monkeypatch):
    from displaymanager.pages import about_page
    monkeypatch.setattr(about_page.platform, "system", lambda: "Linux")
    monkeypatch.setattr(about_page.platform, "release", lambda: "6.8.0")
    assert about_page.system_line() == "Linux 6.8.0"
