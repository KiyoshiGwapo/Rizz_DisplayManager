# Linux Support + Connections Page Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Run the app on Linux (X11 full, Wayland read-only) and add a Connections page that helps a non-technical person get an HDMI TV working.

**Architecture:** `services/display_service.py` becomes an abstract, platform-neutral `DisplayService`, with `WindowsDisplayService` (the existing code, moved) and `LinuxDisplayService` (xrandr / sysfs) under it, picked by `create_display_service()`. The UI reaches cursor and hotkey code only through the `services/input_service.py` and `services/hotkey.py` facades. Connections logic is pure (`utils/connection_kind.py`, `utils/connection_doctor.py`). A thin page renders it, and every display fix goes through the existing `MainWindow.request_mode` → confirm → `SafeApplier`.

**Tech Stack:** Python 3.12, PySide6, mss, ctypes (Windows), python-xlib + `xrandr` CLI (Linux), pytest (offscreen Qt).

**Spec:** `docs/superpowers/specs/2026-12-01-linux-and-connections-design.md`. Read it, including the section "Calls settled after the builder check".

## Global Constraints
- Run tests with `.venv\Scripts\python -m pytest tests -q` from the project root. All 106 existing tests must keep passing.
- Tests never inject real input, register a real hotkey, run a real `subprocess`, or change real displays. Patch `winput`, `GlobalHotkey` and `subprocess.run`.
- Platform modules are imported lazily. Importing any `displaymanager` module on the other OS must not fail: `ctypes.WinDLL` only on win32, `Xlib` only inside Linux functions.
- Every user-visible display change goes through confirm + `SafeApplier` (snapshot, countdown, revert).
- Connections copy is plain language with no jargon. Exact strings are given in the tasks.
- Every exit from Remote View control mode must never leave the cursor clipped or a button stuck (RULES 6–9 still hold).
- Don't make git commits (no commit steps). Don't install global software.
- Wayland reason text, verbatim: `"Your Linux desktop (Wayland) doesn't let apps change screens. Use your system's Display settings, or log in with an X11 session."`

## Review Focus
1. **A TV that's plugged in but switched off on X11.** `xrandr` prints `HDMI-1 connected (normal left inverted right x axis y axis)` with no geometry. This must parse as connected and inactive, so EXTERNAL_OFF triggers. Test in Task 2.
2. **A laptop whose internal panel has an empty `connection`** (DisplayConfig names failed). The panel must not be counted as an external TV. Test in Task 4.
3. **`xrandr` missing or timing out.** `detect()` raises `DisplayError` with a plain message. It must not raise `FileNotFoundError`/`TimeoutExpired`, and the app keeps running. Test in Task 3.
4. **Linux without python-xlib or without X.** Hotkey `register()` returns False and the input calls raise `OSError` (which the widget already handles). Control won't start, and nothing crashes. Test in Task 3.
5. **`safe_mode` when the TV lists no 60 Hz mode.** It returns `None`, so NO_SIGNAL still offers duplicate/extend/redetect and doesn't offer "safe". Test in Task 4.

---

### Task 1: Platform split (base service, Windows backend, facades, capabilities)

**Files:**
- Modify: `displaymanager/models/display.py` (add `Capabilities`)
- Modify: `displaymanager/services/display_service.py` (abstract base + factory)
- Create: `displaymanager/services/windows/backend.py` (`WindowsDisplayService`: the current code, moved)
- Create: `displaymanager/services/input_service.py`, `displaymanager/services/hotkey.py`
- Modify: `displaymanager/ui/widgets/remote_view_widget.py:10-11` (imports only)
- Modify: `displaymanager/app.py` (drop the win32-only exit, use the factory)
- Modify: `diagnose.py` (use the factory)
- Modify: `tests/test_error_handling.py` (re-point `DS` to `displaymanager.services.windows.backend` and `DisplayService()` to `WindowsDisplayService()`)
- Modify: `tests/test_input.py` and any other test that imports `services.windows.*` (module-level `pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows only")`)
- Test: `tests/test_platform.py`

**Interfaces:**
- Produces:
  - `models.display.Capabilities(can_apply: bool = True, can_capture: bool = True, can_control: bool = True, reason: str = "")`, a frozen dataclass.
  - `services.display_service.DisplayService(ABC)`, with these members:
    - abstract: `detect() -> list[Monitor]`, `supported_modes(monitor) -> list[VideoMode]`, `snapshot() -> Snapshot`, `restore(snap) -> None`, `set_extend()`, `set_duplicate()`, `redetect() -> None`, `_apply(layout: Layout) -> None` (backend-specific apply, called after validation)
    - concrete: `capabilities -> Capabilities` (property, default `Capabilities()`), `apply_layout(layout)` (runs the three existing validations from the current `apply_layout`, then calls `self._apply(layout)`), `show_only(device_name)` (moved unchanged)
  - `services.display_service.Snapshot(config: object | None, layout: Layout)`
  - `services.display_service.create_display_service() -> DisplayService`: `WindowsDisplayService` on win32, `LinuxDisplayService` on linux (Task 3; until then, raise `DisplayError("This system is not supported yet.")` for non-win32).
  - `services.windows.backend.WindowsDisplayService(DisplayService)`: the existing behaviour. Its `_apply` is the current dry-run/stage/commit code. `redetect()` calls `SetDisplayConfig(0, None, 0, None, SDC_APPLY | SDC_USE_DATABASE_CURRENT | SDC_FORCE_MODE_ENUMERATION)` through a `displayconfig.force_redetect()` helper (add the constants to `native.py`: SDC_APPLY=0x80, SDC_USE_DATABASE_CURRENT=0xF, SDC_FORCE_MODE_ENUMERATION=0x1000). Log failures and ignore them.
  - `services.input_service`: `get_cursor_pos() -> tuple[int, int]`, `set_cursor_pos(x, y)`, `clip_cursor(x, y, w, h)`, `unclip_cursor()`. Each one lazily delegates to `services.windows.input` on win32 or `services.linux.input` otherwise.
  - `services.hotkey.GlobalHotkey`: on win32, re-exported from `services.windows.hotkey`. Otherwise from `services.linux.hotkey` (Task 3). Until Task 3 exists, a stub class whose `register()` returns False.

- [ ] **Step 1: Write failing tests in `tests/test_platform.py`**
  - `test_factory_picks_windows_on_win32`: monkeypatch `sys.platform` to `"win32"`, patch `displaymanager.services.windows.backend.WindowsDisplayService` with a sentinel class, and assert `create_display_service()` returns an instance of it. Skip unless the platform really is win32.
  - `test_capabilities_default_all_true`: `Capabilities()` has all three flags True and `reason == ""`.
  - `test_apply_layout_validates_before_backend`: a `FakeService(DisplayService)` whose `detect` returns two connected, active monitors `A` and `B` and whose `_apply` records calls:
    - a layout with every config `enabled=False` → `DisplayError("At least one display must stay on.")`, and `_apply` is never called
    - primary not enabled → `DisplayError` with "primary"
    - a config for an unknown device → `DisplayError` with "no longer connected"
    - a valid layout → `_apply` is called once
  - `test_show_only_builds_single_enabled_layout`: with the same fake, `show_only("B")` results in one `_apply` call whose layout has `primary == "B"`, `configs["B"].enabled` True and `configs["A"].enabled` False.
- [ ] **Step 2:** Run `.venv\Scripts\python -m pytest tests/test_platform.py -q`. Expected: FAIL (ImportError on `Capabilities` / `create_display_service`).
- [ ] **Step 3: Implement the interfaces above.** Move the code into `windows/backend.py` without changing its behaviour. Keep the module-level `displayconfig`, `gdi`, `n` and `time` names in `backend.py`, so the re-pointed patches in `test_error_handling.py` hit them. `state.py` keeps type-hinting `DisplayService`. In `remote_view_widget.py`, the import becomes `from ...services import input_service as winput` and `from ...services.hotkey import GlobalHotkey`.
- [ ] **Step 4:** Run `.venv\Scripts\python -m pytest tests -q`. Expected: all pass (106 + new).
- [ ] **Step 5:** Run `.venv\Scripts\python -c "import displaymanager.app, displaymanager.services.display_service, displaymanager.ui.main_window"` and `.venv\Scripts\python diagnose.py`. Expected: no errors, and the same output as before the move.

---

### Task 2: Linux pure parsers (xrandr, sysfs, session detection)

**Files:**
- Create: `displaymanager/services/linux/__init__.py`, `displaymanager/services/linux/xrandr.py`, `displaymanager/services/linux/sysfs.py`, `displaymanager/services/linux/session.py`
- Test: `tests/test_linux_parsers.py`

**Interfaces:**
- Produces:
  - `xrandr.XOutput(name: str, connected: bool, active: bool, primary: bool, x: int, y: int, width: int, height: int, refresh: int, rotation: str, modes: list[tuple[int, int, int]], preferred: tuple[int, int, int] | None)`. `rotation` is one of `normal|left|inverted|right`. `width`/`height` are the effective (rotated) size, and `refresh` is the current rate rounded to an int.
  - `xrandr.parse_query(text: str) -> list[XOutput]`
  - `xrandr.build_apply_args(layout: Layout, all_outputs: list[str]) -> list[str]`: returns `["xrandr", ...]`. It writes `--output N --mode WxH --rate R --pos XxY --rotate ROT [--primary]` for each enabled config, and `--output N --off` for each disabled config and each output in `all_outputs` that isn't in the layout but is listed as active. Mode WxH is the native (unrotated) size. Orientation maps 0→normal, 1→left, 2→inverted, 3→right.
  - `sysfs.Connector(name: str, connected: bool, model: str, modes: list[tuple[int, int]])`
  - `sysfs.read_connectors(root: Path = Path("/sys/class/drm")) -> list[Connector]`. Reads `card*-*` dirs. `name` is the part after `cardN-`. `connected` is `status == "connected"`. `model` is the EDID 0xFC descriptor text, or `""`. `modes` are parsed from the lines of the `modes` file (e.g. `1920x1080`), deduplicated in order. Unreadable files give defaults and never raise.
  - `session.detect_session(env: Mapping[str, str], which: Callable[[str], str | None] = shutil.which) -> str`: returns `"wayland"`, `"x11"` or `"headless"`, following the rules in the spec.

- [ ] **Step 1: Write failing tests.** Use this fixture text, which covers a laptop panel, an HDMI TV that's plugged in but off, and a disconnected output:

```
Screen 0: minimum 8 x 8, current 1920 x 1080, maximum 32767 x 32767
eDP-1 connected primary 1920x1080+0+0 (normal left inverted right x axis y axis) 344mm x 194mm
   1920x1080     60.02*+  48.00
   1280x720      60.00
HDMI-1 connected (normal left inverted right x axis y axis)
   3840x2160     30.00 +  25.00
   1920x1080     60.00    50.00
DP-1 disconnected (normal left inverted right x axis y axis)
```

  - `test_parse_laptop_and_tv_off`:
    - `eDP-1`: active, primary, (0, 0, 1920, 1080), refresh 60, preferred (1920, 1080, 60)
    - `HDMI-1`: connected, not active, preferred (3840, 2160, 30), and modes include (1920, 1080, 60) and (1920, 1080, 50)
    - `DP-1`: not connected
  - `test_parse_rotated_and_extended`: `HDMI-1 connected 1080x1920+1920+0 left (normal ...)` gives active, rotation `"left"`, x 1920, width 1080, height 1920.
  - `test_build_apply_args`: a layout with eDP-1 enabled as primary at 0,0 (1920x1080@60, landscape) and HDMI-1 enabled at 1920,0 portrait (effective 1080x1920 @60), plus `all_outputs=["eDP-1","HDMI-1","DP-1"]` where DP-1 isn't active, produces exactly:
    `["xrandr","--output","eDP-1","--mode","1920x1080","--rate","60","--pos","0x0","--rotate","normal","--primary","--output","HDMI-1","--mode","1920x1080","--rate","60","--pos","1920x0","--rotate","left"]`
  - `test_build_apply_args_off`: a disabled config produces `--output X --off`.
  - `test_read_connectors(tmp_path)`:
    - `card0-HDMI-A-1/status` = "connected\n", `modes` = "1920x1080\n1920x1080\n1280x720\n", and no edid file → `Connector("HDMI-A-1", True, "", [(1920,1080),(1280,720)])`
    - `card0-eDP-1/status` = "disconnected" → not connected
  - `test_detect_session`:
    - `{"XDG_SESSION_TYPE":"wayland","DISPLAY":":0"}` → wayland
    - `{"WAYLAND_DISPLAY":"wayland-0"}` → wayland
    - `{"DISPLAY":":0"}` with `which` returning a path → x11
    - `{"DISPLAY":":0"}` with `which` returning None → headless
    - `{}` → headless
- [ ] **Step 2:** Run `.venv\Scripts\python -m pytest tests/test_linux_parsers.py -q`. Expected: FAIL (ImportError).
- [ ] **Step 3: Implement the parsers.** Mode lines: the first token is `WxH` and the rest are rates, each optionally suffixed with `*` (current) and/or `+` (preferred). An output header with no `WxH+X+Y` token is inactive. Rotation is the word right after the geometry, when it's one of `left|inverted|right`.
- [ ] **Step 4:** Run the tests. Expected: PASS. Then run the full suite. Expected: all pass.

---

### Task 3: Linux backend, Linux input/hotkey, capability gating in the UI, packaging

**Files:**
- Create: `displaymanager/services/linux/backend.py`, `displaymanager/services/linux/input.py`, `displaymanager/services/linux/hotkey.py`
- Modify: `displaymanager/services/display_service.py` (the factory returns `LinuxDisplayService` on linux), `displaymanager/services/hotkey.py`
- Modify: `displaymanager/pages/remote_view_page.py`, `displaymanager/pages/live_wall_page.py` (gate on capabilities)
- Modify: `requirements.txt` (add `python-xlib>=0.33; sys_platform == "linux"`)
- Create: `run.sh` (bash: create `.venv` with `python3 -m venv` if missing, `pip install -r requirements.txt`, `exec .venv/bin/python main.py "$@"`)
- Modify: `diagnose.py` (on linux, print the session and the detected monitors)
- Test: `tests/test_linux_backend.py`, `tests/test_linux_input.py`

**Interfaces:**
- Consumes: Task 1 `DisplayService`, `Capabilities`, `Snapshot`. Task 2 `parse_query`, `build_apply_args`, `read_connectors`, `detect_session`.
- Produces:
  - `LinuxDisplayService(session: str | None = None, runner=subprocess.run, sysfs_root: Path = Path("/sys/class/drm"))`. `session` defaults to `detect_session(os.environ)`. `runner` and `sysfs_root` are injectable for tests.
  - `capabilities`:
    - x11 → all True
    - wayland/headless → `Capabilities(False, False, False, WAYLAND_REASON)`
    - On x11 where `import Xlib` fails → `can_control=False` with reason `"Install python-xlib to control screens from the app."`
  - `detect()`:
    - On x11, it runs `["xrandr","--query"]` with `capture_output=True, text=True, timeout=10`. It maps each connected `XOutput` to a `Monitor`, with `device_name` = `monitor_id` = the output name, `name` = the output name (the EDID model from sysfs when the connector name matches after normalising `HDMI-A-1`↔`HDMI-1`), and `connection` = `""` (the kind is derived from the name in Task 4).
    - On wayland/headless, it builds monitors from `read_connectors()` (connected only, active=True, first mode, laid out side by side, the first one primary, refresh 60).
    - `FileNotFoundError`, `subprocess.TimeoutExpired` and non-zero exit → `DisplayError("Could not read displays from xrandr: <detail>")`.
  - `supported_modes(mon)` comes from the last parsed `modes` for that output, as `VideoMode` (landscape), sorted like the Windows backend.
  - `snapshot()` returns `Snapshot(None, Layout.from_monitors(detect()))`. `restore(snap)` calls `self._apply(snap.layout)` with outputs not in the layout turned off.
  - `_apply(layout)` runs `build_apply_args(layout, all_outputs)`. Non-zero exit → `DisplayError(stderr.strip() or "xrandr failed")`.
  - `set_extend()`: every connected output gets its `preferred` mode, placed left to right by `Monitor.number`. The current primary stays primary.
  - `set_duplicate()`: pick the largest (w, h) present in every connected output's modes, with the highest rate common to all (else that output's best rate), every output at 0,0. If there's no common size → `xrandr --output P --auto` plus `--output X --auto --same-as P` for each other output.
  - `redetect()` runs `xrandr --query` and ignores the result.
  - When `can_apply` is False, `_apply`, `set_extend`, `set_duplicate` and `restore` raise `DisplayError(WAYLAND_REASON)`.
  - `services.linux.input`: the same four functions as the Windows module. `Xlib.display.Display()` is opened lazily and cached. `get_cursor_pos` uses `root.query_pointer()`. `set_cursor_pos` uses `root.warp_pointer(x, y)` then `display.sync()`. `clip_cursor` stores the rect, and if the pointer is outside it, warps the pointer to the nearest point inside. `unclip_cursor` clears the rect and never raises. Any Xlib or import failure is raised as `OSError`.
  - `services.linux.hotkey.GlobalHotkey(QObject)`: the same API as the Windows one. `register()` does `XGrabKey(Space keycode, modifiers in {0, LockMask, Mod2Mask, LockMask|Mod2Mask}, GrabModeAsync)` on root, syncs, and catches BadAccess through an error handler, returning False. It reads events on a `QSocketNotifier(display.fileno())` and emits `triggered` on KeyPress of Space. `unregister()` ungrabs and never raises. Any import/X failure → `register()` returns False.
  - `RemoteViewPage` / `LiveWallPage`: when `state.service.capabilities.can_capture` is False, show `capabilities.reason` in the existing warning/muted label and don't start capture. When `can_control` is False, disable the control button.

- [ ] **Step 1: Write failing tests in `tests/test_linux_backend.py`.** Use a `FakeRunner(outputs: dict[tuple, CompletedProcess])` that records its calls and reuses the Task 2 fixture text.
  - `test_detect_x11_maps_outputs`: two monitors. `HDMI-1` has `connected=True, active=False`. `eDP-1` is primary.
  - `test_detect_missing_xrandr_raises_display_error`: the runner raises `FileNotFoundError` → `DisplayError`. A `TimeoutExpired` → `DisplayError`.
  - `test_apply_failure_raises_with_stderr`: returncode 1 with stderr `"xrandr: Configure crtc 0 failed"` → `DisplayError` containing that text.
  - `test_set_extend_places_left_to_right`: the recorded args contain `--output eDP-1 ... --pos 0x0` and `--output HDMI-1 --mode 3840x2160 --rate 30 --pos 1920x0`.
  - `test_set_duplicate_uses_common_mode`: both outputs use `--mode 1920x1080 --rate 60 --pos 0x0`.
  - `test_wayland_is_read_only(tmp_path monkeypatched sysfs root)`: `capabilities.can_apply` is False, `detect()` returns the sysfs monitors, and `set_extend()` raises `DisplayError(WAYLAND_REASON)` without calling the runner.
  - `test_factory_picks_linux`: monkeypatch `sys.platform="linux"` → `isinstance(create_display_service(), LinuxDisplayService)` (with a session override env so nothing is executed at construction).
- [ ] **Step 2: Write failing tests in `tests/test_linux_input.py`.** Inject a fake `Xlib` package through `monkeypatch.setitem(sys.modules, ...)`, with fakes for `Xlib.display.Display`, `X` constants and `error.BadAccess`.
  - `test_clip_warps_back_inside`: the pointer is at (5000, 10) and `clip_cursor(0,0,1920,1080)` warps to (1919, 10).
  - `test_unclip_never_raises` even when the display raises.
  - `test_missing_xlib_raises_oserror`: with `sys.modules["Xlib"] = None`, `get_cursor_pos()` raises `OSError` (Review Focus 4).
  - `test_hotkey_register_false_without_xlib`: `GlobalHotkey().register()` returns False when Xlib is missing.
  - `test_hotkey_register_false_on_badaccess`: the fake grab triggers the error handler → False, and nothing is left grabbed.
- [ ] **Step 3: Write failing UI tests** (in `tests/test_linux_backend.py` or the existing page tests). Using an `AppState` whose service reports `Capabilities(False, False, False, "R")`:
  - `RemoteViewPage` shows "R" and its control button is disabled after `show()`, and the grabber is never started (patch it)
  - `LiveWallPage` shows "R" and doesn't start `MultiGrabber`
- [ ] **Step 4:** Run the new tests. Expected: FAIL.
- [ ] **Step 5: Implement.** Keep all `Xlib` imports inside functions/methods.
- [ ] **Step 6:** Run `.venv\Scripts\python -m pytest tests -q`. Expected: all pass.

---

### Task 4: Connection kinds, doctor, safe mode, system links

**Files:**
- Create: `displaymanager/utils/connection_kind.py`, `displaymanager/utils/connection_doctor.py`, `displaymanager/services/system_links.py`
- Modify: `displaymanager/services/display_service.py` (add `set_safe_mode` to the base)
- Test: `tests/test_connection_doctor.py`

**Interfaces:**
- Consumes: Task 1 `DisplayService`, `Capabilities`.
- Produces:
  - `ConnKind(Enum)`: `HDMI, DISPLAYPORT, USB_ADAPTER, WIRELESS, BUILT_IN, VGA, DVI, VIRTUAL, OTHER, UNKNOWN`. Properties:
    - `.label`: "HDMI", "DisplayPort / USB-C", "USB display adapter", "Wireless", "Built-in screen", "VGA", "DVI", "Virtual screen", "Other", "Unknown"
    - `.icon`: one of the icon names `"hdmi"`, `"monitor"`, `"usb"`, `"wireless"`, `"laptop"`, which Task 5 adds to `icons.py`
    - `.is_external`: True for HDMI, DISPLAYPORT, USB_ADAPTER, WIRELESS, VGA, DVI, OTHER
  - `kind_of(connection: str, device_name: str) -> ConnKind`. It matches the Windows `connection` strings first (exact `_OUTPUT_TECH` values from `services/windows/displayconfig.py`):
    - HDMI → HDMI
    - DisplayPort → DISPLAYPORT
    - "DisplayPort (embedded)", Internal, LVDS → BUILT_IN
    - Miracast → WIRELESS
    - "Wired (indirect)" → USB_ADAPTER
    - "Virtual (indirect)" → VIRTUAL
    - DVI → DVI
    - VGA → VGA
    - any other non-empty text → OTHER

    When `connection` is empty, it matches the Linux name prefix, case-insensitively:
    - `HDMI` → HDMI
    - `DP` → DISPLAYPORT
    - `eDP`/`LVDS`/`DSI` → BUILT_IN
    - `DVI-I-<n>-<n>` (DisplayLink style, with two numeric parts) → USB_ADAPTER, else `DVI` → DVI
    - `VGA` → VGA
    - `Virtual` → VIRTUAL
    - otherwise UNKNOWN

    Note that `eDP` is checked before `DP`.
  - `DiagState(Enum)`: `NO_EXTERNAL, EXTERNAL_OFF, NO_SIGNAL, WORKING, READ_ONLY`
  - `Diagnosis(state, title: str, detail: str, target: str, fixes: list[str], checklist: list[str], tip: str = "")`, a dataclass
  - `pick_target(externals: list[Monitor], newest: list[str]) -> Monitor | None`: the most recent device in `newest` that's present, else the first HDMI one, else the lowest `number`.
  - `diagnose(monitors: list[Monitor], caps: Capabilities, tv_no_signal: bool, newest: list[str] = (), safe_available: bool = True) -> Diagnosis`. It follows the spec's rules and copy exactly. Fix keys: `"duplicate","extend","only","safe","redetect","cast","sound"`.
    - NO_SIGNAL fixes: `["safe","redetect","duplicate","extend"]`, with `"safe"` dropped when `safe_available` is False.
    - WORKING fixes: `["sound","duplicate","extend"]`, with tip `"No sound on the TV? Pick the TV in Sound settings."`
    - When `caps.can_apply` is False: state READ_ONLY. The title is the rule's title, the detail is the rule's detail + `"\n\n" + caps.reason`, fixes keep only `"cast"` and `"sound"`, and the checklist is kept.
  - `NO_EXTERNAL_CHECKLIST: list[str]` with the five items from the spec, worded plainly:
    1. "Push the HDMI cable in firmly at both ends."
    2. "Turn the TV on."
    3. "Press Input or Source on the TV remote and pick the HDMI port you used (HDMI 1, 2 or 3)."
    4. "Try another HDMI port on the TV, or another cable."
    5. "Some laptops need a key press to send the picture out: Fn plus the key with a screen icon."
  - `NO_SIGNAL_CHECKLIST`: items 3 and 4.
  - `safe_mode(modes: list[VideoMode]) -> VideoMode | None`, following the spec.
  - `DisplayService.set_safe_mode(device_name: str) -> None`: detect, find the device (if it isn't active → `DisplayError("That display is not on.")`), call `mode = safe_mode(self.supported_modes(mon))` (None → `DisplayError("No picture size that TVs usually accept was found.")`), build the layout from active monitors with that device's width/height/refresh set to the mode (rotated if portrait), then `apply_layout`.
  - `system_links.open_cast_settings() -> bool` and `open_sound_settings() -> bool`, following the spec. They use `os.startfile` on win32 and `subprocess.Popen` (list args, detached) of the first tool `shutil.which` finds on linux, and return False on any failure or when no tool is found.

- [ ] **Step 1: Write failing tests in `tests/test_connection_doctor.py`.** Build monitors with a helper `mon(dev, conn, connected=True, active=True, primary=False, number via dev)`.
  - `test_kind_of_windows_strings`: a table covering every mapping listed above.
  - `test_kind_of_linux_names`: `HDMI-1`, `HDMI-A-1` → HDMI; `eDP-1` → BUILT_IN; `DP-2` → DISPLAYPORT; `DVI-I-1-1` → USB_ADAPTER; `DVI-D-0` → DVI; `""` → UNKNOWN.
  - `test_no_external`: only `mon("\\.\DISPLAY1","Internal")` → NO_EXTERNAL, fixes `["redetect","cast"]`, and 5 checklist items.
  - `test_empty_connection_panel_not_external` (Review Focus 2): only a monitor with `connection=""` and `device_name="\\.\DISPLAY1"` → NO_EXTERNAL.
  - `test_external_off`: internal active plus HDMI `active=False` → EXTERNAL_OFF, fixes `["duplicate","extend","only"]`, and target is the HDMI device.
  - `test_no_signal`: the HDMI is active and `tv_no_signal=True` → NO_SIGNAL with `"safe"` first. With `safe_available=False`, `"safe"` isn't in the fixes and `"redetect"` is (Review Focus 5).
  - `test_working`: the HDMI is active → WORKING, `"sound"` is in the fixes, and the tip is set.
  - `test_read_only`: `Capabilities(False, False, False, "R")` with the TV off → READ_ONLY, `"R"` is in the detail, and none of duplicate/extend/only/safe are in the fixes.
  - `test_pick_target`: DP (number 2) and HDMI (number 3): newest `["DP"]` → DP; no newest → HDMI; two DPs → the lowest number.
  - `test_safe_mode`:
    - modes containing (1920,1080,60) → that mode
    - modes [(3840,2160,30),(1280,720,60),(1600,900,60)] → (1600,900,60)
    - [(3840,2160,60)] → (3840,2160,60)
    - [(3840,2160,30)] → None
  - `test_set_safe_mode_applies`: with Task 1's `FakeService` extended with `supported_modes`, `set_safe_mode("B")` ends with `_apply` receiving B at 1920x1080@60.
  - `test_system_links_false_when_no_tool`: on linux, patch `shutil.which` to return None → both functions return False. On win32, patch `os.startfile` to raise `OSError` → False.
- [ ] **Step 2:** Run the tests. Expected: FAIL.
- [ ] **Step 3: Implement.** Write the titles and details as specified in the spec section "Design — Connections page".
- [ ] **Step 4:** Run `.venv\Scripts\python -m pytest tests -q`. Expected: all pass.

---

### Task 5: Connections page, icons, sidebar and main-window wiring

**Files:**
- Create: `displaymanager/pages/connections_page.py`
- Modify: `displaymanager/ui/icons.py` (add `connections` (plug), `hdmi`, `usb`, `wireless`, `laptop`, in the same stroke SVG style)
- Modify: `displaymanager/ui/sidebar.py` (insert "Connections"/`connections` before About)
- Modify: `displaymanager/ui/main_window.py` (add the page at stack index 5 with About at 6, connect `modeRequested`, add the "safe" kind)
- Test: `tests/test_connections_page.py`

**Interfaces:**
- Consumes: Task 4 `diagnose`, `pick_target`, `kind_of`, `safe_mode`, `system_links`, `DisplayService.set_safe_mode`, `redetect`.
- Produces:
  - `ConnectionsPage(state: AppState)`, with these members:
    - signal `modeRequested(str, str)`
    - attributes `status_title: QLabel`, `status_detail: QLabel`, `fix_buttons: dict[str, QPushButton]` (only the fixes currently offered), `no_signal_btn: QPushButton` (checkable, text "My TV says No signal"), `rows: list[QWidget]` (one per known monitor), `diagnosis: Diagnosis`
    - methods `refresh_view()` and `_run_fix(key: str)`
  - Button labels by key:
    - duplicate "Show same picture on TV"
    - extend "Use TV as second screen"
    - only "TV only"
    - safe "Fix 'No signal'"
    - redetect "Look for screens again"
    - cast "Cast wirelessly"
    - sound "Sound settings"
  - `_run_fix` behaviour:
    - duplicate/extend → `modeRequested.emit(kind, target)`
    - only → `modeRequested.emit("only", target)`
    - safe → `modeRequested.emit("safe", target)`
    - redetect → `state.service.redetect()` then `state.refresh(reset_pending=True)`, with exceptions sent to `state.message`
    - cast/sound → `system_links.open_*()`. False → `state.message.emit("Open your system's Cast settings.")` / `"Open your system's Sound settings."`
  - Row status texts: "On" plus " · WxH", "Plugged in, picture off", "Unplugged". The row title is `f"Display {mon.number} - {mon.name}"` and the kind label comes from `kind_of(mon.connection, mon.device_name).label`.
  - New-screen tracking: `_seen` is set to the external devices present at construction. On each refresh, external devices not in `_seen` are appended to `_newest` and added to `_seen`, and if any were new this refresh, the title is prefixed with `"New screen found: <kind label>. "`. `tv_no_signal` resets (button unchecked) when the target changes or the target unplugs.
  - `MainWindow.request_mode(kind="safe", device)`: text `f"set Display {num} to a picture size most TVs accept ({w}×{h} at {hz} Hz)"`, using `safe_mode(state.service.supported_modes(mon))`. Then it calls `self.applier.run(lambda: svc.set_safe_mode(device))`. If that returns True (kept), it calls `self.connections.clear_no_signal()`. If there's no safe mode → `state.message.emit("No picture size that TVs usually accept was found.")`.
  - `ConnectionsPage.clear_no_signal()` unchecks the button and re-diagnoses.

- [ ] **Step 1: Write failing tests in `tests/test_connections_page.py`.** Use a fake service with `capabilities`, `detect`, `supported_modes` and `redetect` as a Mock, with `AppState(fake, AppSettings())` patched to avoid disk writes if the existing page tests do that. Copy the fixture pattern from `tests/test_live_wall_page.py`.
  - `test_tv_off_shows_mode_buttons`: internal + HDMI off → `fix_buttons` keys are {duplicate, extend, only}, the title starts with "Your TV is plugged in", and clicking "Use TV as second screen" emits `("extend", hdmi_device)`.
  - `test_no_external_shows_checklist_and_redetect`: clicking redetect calls `service.redetect` once.
  - `test_no_signal_toggle_switches_to_safe`: HDMI active, check `no_signal_btn` → `"safe"` is in `fix_buttons`, and clicking it emits `("safe", hdmi)`.
  - `test_rows_rebuild_on_monitors_changed`: changing the fake's `detect` result then calling `state.refresh(reset_pending=True)` changes `len(rows)`.
  - `test_new_screen_banner`: start with internal only, then add HDMI and refresh → the title starts with "New screen found: HDMI."
  - `test_read_only_hides_display_fixes`: caps `can_apply=False` → none of duplicate/extend/only/safe are in `fix_buttons`, and the reason is shown in `status_detail`.
  - `test_cast_fallback_message`: patch `system_links.open_cast_settings` to return False → `state.message` is emitted with "Open your system's Cast settings."
  - `test_main_window_safe_kind_uses_safe_applier`: build `MainWindow` with the fake state, patch `_confirm` → True and `applier.run` → a Mock returning True, call `request_mode("safe", hdmi)` → `run` is called once and the lambda calls `service.set_safe_mode(hdmi)`.
  - `test_sidebar_indices`: `NAV_ITEMS == ["Overview","Display Settings","Display Arrangement","Live Wall","Remote View","Connections","About"]`.
- [ ] **Step 2:** Run the tests. Expected: FAIL.
- [ ] **Step 3: Implement.** Follow `live_wall_page.py` / `overview_page.py` for the layout, object names (`h1`, `muted`, card frames) and scroll area. The helper card goes on top, then a "Screens" heading, then the rows.
- [ ] **Step 4:** Run `.venv\Scripts\python -m pytest tests -q`. Expected: all pass.
- [ ] **Step 5:** Smoke-check by running `.venv\Scripts\python -c "from displaymanager.ui.main_window import MainWindow"` with `QT_QPA_PLATFORM=offscreen`. Expected: no error.

---

### Task 6: Docs (simple — Haiku)

**Files:** `docs/RULES.md` (rule 1 → "Windows 10/11 and Linux (X11 full, Wayland read-only). Anything that calls the OS lives in `services/`; UI never calls the OS directly."), `CLAUDE.md` (Linux run via `./run.sh`; the git repo now exists, so don't commit unless asked; add a Connections line), `docs/PROJECT_STRUCTURE.md` (the new files), `docs/ARCHITECTURE.md` (backend split + Connections), `README.md` (Linux section, Connections page, manual checks), `docs/TASK.md` (a new "Done — Linux + Connections" section with the test count and these manual items: HDMI TV on Windows for each state/fix; Linux X11 detect/apply/Remote View; Wayland starts read-only), `docs/MEMORY.md` (2026-12-01 decisions: backend split, Wayland read-only, Connections = guided helper (approach A), sound opens settings only, Connections placed before About).

- [ ] **Step 1:** Make the edits.
- [ ] **Step 2:** Run `.venv\Scripts\python -m pytest tests -q`. Expected: all pass (docs-only change; this confirms nothing else moved).
