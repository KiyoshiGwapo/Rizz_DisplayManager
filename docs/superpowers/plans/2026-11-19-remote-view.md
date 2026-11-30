# Remote View Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A Remote View page that shows a live picture of one extended display and lets the user hover, click, drag, scroll and type on it from inside Display Manager.

**Architecture:** `mss` grabs frames of the chosen monitor's rect; a preview widget draws them letterboxed and maps preview points to virtual-desktop pixels; real mouse input is injected with `SendInput`, then the real cursor is put back on the preview. Keyboard needs no forwarding: the injected click focuses the target window.

**Tech Stack:** Python 3.10+, PySide6 (existing), `mss` (new), ctypes `SendInput` / `RegisterHotKey`, pytest (dev only, new).

**Spec:** `docs/superpowers/specs/2026-11-19-remote-view-design.md`

**Model tiers (user request):** each task names the model for its subagent. `haiku` = small mechanical tasks; `sonnet` = tasks with Windows APIs, threads or UI logic. Reviewers use `sonnet`.

**No git repo exists in this folder**, so there are no commit steps. If the user runs `git init`, commit after each task.

## Global Constraints

- Windows 10/11 only; Python 3.10+; PySide6 `>=6.6,<7` stays.
- New runtime dependency: `mss` only. pytest goes in `requirements-dev.txt`, not `requirements.txt`.
- UI talks only to services; pages in `displaymanager/pages/`, widgets in `displaymanager/ui/widgets/`, Windows bindings in `displaymanager/services/windows/`.
- Monitor rect source of truth: `Monitor.x, y, width, height` (virtual-desktop px, rotation already applied).
- Exit hotkey fixed: `Ctrl+Alt+Home`. Capture target ~24 fps, stops when page not visible.
- Every exit from control mode calls `release_all()` (no stuck buttons).
- Follow existing style: `from __future__ import annotations`, short module docstrings, dataclasses for plain data.

## Review Focus

1. Monitor left of / above the primary has negative `x`/`y`: clicks must still land correctly (Task 1, 2 tests).
2. Click or drag starting in the letterbox bars of the preview does nothing (Task 1 test).
3. App loses focus or the hotkey fires mid-drag: no button stays pressed (Task 5 test).
4. Target monitor unplugged or its resolution changed while controlling: control ends, no crash (Task 6 test).
5. Portrait/rotated target monitor maps correctly (Task 1 test).

## File Structure

| File | Responsibility |
|---|---|
| `displaymanager/utils/remote_map.py` (new) | Pure maths: letterbox rect, preview point -> monitor px |
| `displaymanager/services/windows/input.py` (new) | `SendInput` wrappers + `release_all()` |
| `displaymanager/services/capture_service.py` (new) | `ScreenGrabber`: frames of a monitor rect as `QImage` |
| `displaymanager/services/windows/hotkey.py` (new) | Global `Ctrl+Alt+Home` via `RegisterHotKey` |
| `displaymanager/ui/widgets/remote_view_widget.py` (new) | Draws frames, forwards mouse/wheel, owns control state |
| `displaymanager/pages/remote_view_page.py` (new) | Monitor picker, buttons, status line, wiring |
| `ui/sidebar.py`, `ui/main_window.py` (modify) | Register the page |
| `requirements.txt`, `requirements-dev.txt`, `README.md` (modify/new) | Dependencies and docs |
| `tests/` (new) | pytest for pure logic; hardware checks stay manual |

---

### Task 1: Coordinate mapping (model: haiku)

**Files:**
- Create: `displaymanager/utils/remote_map.py`, `tests/test_remote_map.py`, `requirements-dev.txt` (`pytest>=8`)

**Interfaces:**
- Produces: `fit_rect(src_w:int, src_h:int, box_w:int, box_h:int) -> tuple[float,float,float,float]` (x, y, w, h of the image letterboxed and centred in the box); `widget_to_monitor(px:float, py:float, box_w:int, box_h:int, mon_x:int, mon_y:int, mon_w:int, mon_h:int) -> tuple[int,int] | None` (None when the point is in a letterbox bar).

- [ ] **Step 1:** Write tests in `tests/test_remote_map.py`: `test_fit_wide_in_square_box` (1920x1080 in 400x400 -> w=400, h=225, y=87.5); `test_center_maps_to_monitor_center` (monitor at x=1920,y=0, 1920x1080, box 960x540: point (480,270) -> (2880,540)); `test_letterbox_bar_returns_none`; `test_negative_origin` (monitor x=-1920,y=-200, 1920x1080: top-left of image -> (-1920,-200)); `test_portrait_monitor` (mon_w=1080, mon_h=1920 in 400x400 box: centre maps to centre, left bar -> None).
- [ ] **Step 2:** Run `.venv\Scripts\python -m pytest tests/test_remote_map.py -v`; expect FAIL (module missing).
- [ ] **Step 3:** Implement both functions; clamp results to `[mon_x, mon_x+mon_w-1]` etc.
- [ ] **Step 4:** Run the tests; expect 5 PASS.

---

### Task 2: SendInput wrappers (model: sonnet)

**Files:**
- Create: `displaymanager/services/windows/input.py`, `tests/test_input.py`
- Modify: `displaymanager/services/windows/native.py` (add INPUT/MOUSEINPUT structs and `SendInput` binding, following its existing style)

**Interfaces:**
- Produces: `normalize_abs(x:int, y:int) -> tuple[int,int]` (0..65535 across the virtual desktop, using `GetSystemMetrics` `SM_XVIRTUALSCREEN/YVIRTUALSCREEN/CXVIRTUALSCREEN/CYVIRTUALSCREEN`; the metric reader is a module-level function `virtual_screen() -> tuple[int,int,int,int]` so tests can patch it); `move_abs(x:int, y:int) -> None`; `button(name:str, down:bool) -> None` (`"left"|"right"|"middle"`); `wheel(delta:int, horizontal:bool=False) -> None`; `release_all() -> None` (sends up for all three buttons).
- Consumes: nothing.

- [ ] **Step 1:** Write `test_normalize_negative_origin` (patch `virtual_screen` to `(-1920, 0, 3840, 1080)`: `normalize_abs(-1920, 0)` -> `(0, 0)`; `normalize_abs(1919, 1079)` -> `(65535, 65535)` within ±1) and `test_input_struct_size` (`sizeof(INPUT)` is 40 on 64-bit).
- [ ] **Step 2:** Run `.venv\Scripts\python -m pytest tests/test_input.py -v`; expect FAIL.
- [ ] **Step 3:** Implement. Use `MOUSEEVENTF_ABSOLUTE | MOUSEEVENTF_VIRTUALDESK | MOUSEEVENTF_MOVE` for `move_abs`; wheel delta is in WHEEL_DELTA units (120 per notch), `MOUSEEVENTF_HWHEEL` when horizontal. A `SendInput` return of 0 raises `OSError` with the Windows error.
- [ ] **Step 4:** Run the tests; expect PASS. Manual: in a Python shell run `move_abs(100,100)` and confirm the cursor jumps there.

---

### Task 3: Screen grabber (model: sonnet)

**Files:**
- Create: `displaymanager/services/capture_service.py`, `tests/test_capture.py`
- Modify: `requirements.txt` (add `mss>=9`)

**Interfaces:**
- Produces: `class ScreenGrabber(QObject)` with signal `frame = Signal(QImage)`; `set_target(x:int, y:int, w:int, h:int) -> None`; `start() -> None`; `stop() -> None`; property `running: bool`. Frames are downscaled so the long side is at most 1280 px and delivered on the GUI thread. Frame interval is 1/24 s; if one grab takes longer than the interval, the next is skipped, never queued.

- [ ] **Step 1:** Install: `.venv\Scripts\pip install mss pytest`. Write `test_grabber_emits_frame` (pytest-qt is not used; use `QCoreApplication` + `QEventLoop` with a 3 s timeout; target the primary monitor rect from `QGuiApplication.primaryScreen().geometry()` scaled by `devicePixelRatio`; assert a `QImage` with `width()>0` arrives) and `test_stop_stops_frames`.
- [ ] **Step 2:** Run the test; expect FAIL.
- [ ] **Step 3:** Implement with a worker `QThread`; `mss` instances are not thread-safe across threads, so create the `mss.mss()` object inside the worker thread. Convert BGRA bytes to `QImage.Format_RGB32` and `.copy()` before emitting so the buffer outlives the grab.
- [ ] **Step 4:** Run the tests; expect PASS.

---

### Task 4: Preview widget, view-only (model: sonnet)

**Files:**
- Create: `displaymanager/ui/widgets/remote_view_widget.py`, `tests/test_remote_view_widget.py`

**Interfaces:**
- Consumes: `fit_rect`, `widget_to_monitor` (Task 1).
- Produces: `class RemoteViewWidget(QWidget)`: `set_frame(img: QImage) -> None`; `set_monitor_rect(x:int, y:int, w:int, h:int) -> None`; `clear() -> None` (shows "No display selected"); property `monitor_rect`. It paints the latest frame letterboxed using `fit_rect`, with a thin border in the theme text colour (accent colour is added in Task 5).

- [ ] **Step 1:** Write `test_paint_without_frame_does_not_crash` and `test_set_frame_updates_size_hint` (offscreen Qt; `QT_QPA_PLATFORM=offscreen`).
- [ ] **Step 2:** Run; expect FAIL.
- [ ] **Step 3:** Implement `paintEvent` only. No input handling yet. Use `SmoothTransformation` only when the frame is downscaled by more than 2x, otherwise `FastTransformation`.
- [ ] **Step 4:** Run; expect PASS.

---

### Task 5: Control mode, input forwarding, hotkey (model: sonnet)

**Files:**
- Modify: `displaymanager/ui/widgets/remote_view_widget.py`
- Create: `displaymanager/services/windows/hotkey.py`, `tests/test_control_mode.py`

**Interfaces:**
- Consumes: `input.move_abs/button/wheel/release_all` (Task 2), `widget_to_monitor` (Task 1).
- Produces on the widget: `begin_control() -> None`; `end_control() -> None` (always calls `input.release_all()` then restores the cursor); property `controlling: bool`; signal `controlChanged = Signal(bool)`. Hotkey module: `class GlobalHotkey(QObject)` with `triggered = Signal()`, `register() -> bool`, `unregister() -> None` (Ctrl+Alt+Home; uses `QAbstractNativeEventFilter` for `WM_HOTKEY`; `register` returns False if another app owns the key).

**Behaviour decision (changes the spec's wording, same intent):** after *every* injected mouse event the real cursor is put straight back on the preview with `QCursor.setPos`, not only after release. Reason: if the cursor stays on the target display, the physical mouse keeps moving it from there and the widget stops receiving events. Qt keeps mouse capture while a button is held, so drags keep arriving.

- [ ] **Step 1:** Write tests with `input` patched by a recorder: `test_click_in_image_injects_move_then_down_up`; `test_click_in_letterbox_injects_nothing`; `test_end_control_releases_all` (press left, call `end_control()`, assert `release_all` called); `test_focus_out_while_dragging_ends_control`; `test_wheel_injects_wheel_with_delta`; `test_events_ignored_when_not_controlling`.
- [ ] **Step 2:** Run; expect FAIL.
- [ ] **Step 3:** Implement `mousePressEvent/Move/Release/DoubleClick/wheelEvent`. Each: map with `widget_to_monitor`; if None, ignore; else save `QCursor.pos()`, `input.move_abs`, then the button/wheel call, then `QCursor.setPos(saved)`. Enable `setMouseTracking(True)` for hover. Handle `focusOutEvent`, `hideEvent` and `QApplication.applicationStateChanged` (inactive) by calling `end_control()`. Draw the border in the theme accent colour while controlling.
- [ ] **Step 4:** Implement `GlobalHotkey`; widget `begin_control` registers it, `end_control` unregisters it, and `triggered` calls `end_control`.
- [ ] **Step 5:** Run the tests; expect PASS. Manual feel check, after Task 6: hover over a button on the target display shows its hover highlight; if the highlight flickers or is lost after the snap-back, report it to the user instead of changing the approach.

---

### Task 6: Page, sidebar and wiring (model: sonnet)

**Files:**
- Create: `displaymanager/pages/remote_view_page.py`, `tests/test_remote_view_page.py`
- Modify: `displaymanager/ui/sidebar.py:6` (insert `"Remote View"` into `NAV_ITEMS` before `"About"`), `displaymanager/ui/main_window.py:33-36` (insert `RemoteViewPage(state)` before `AboutPage()` in the page tuple)

**Interfaces:**
- Consumes: `AppState.active`, `AppState.monitor(device)`, `AppState.monitorsChanged`; `ScreenGrabber` (Task 3); `RemoteViewWidget` (Tasks 4, 5).
- Produces: `class RemoteViewPage(QWidget)` with `__init__(state: AppState, parent=None)`.

- [ ] **Step 1:** Write tests with a fake `AppState`-like object: `test_picker_lists_active_monitors`; `test_monitor_removed_ends_control_and_clears` (remove the monitor, emit `monitorsChanged`, assert not controlling and the widget shows the empty state); `test_resolution_change_updates_rect` (change the monitor's width/height, emit, assert the widget's `monitor_rect` updates and capture target follows); `test_hidden_page_stops_grabber`.
- [ ] **Step 2:** Run; expect FAIL.
- [ ] **Step 3:** Implement the page in the style of `ArrangementPage`: h1 "Remote View", muted hint, `QComboBox` of active monitors ("Display N - model"), the widget, a **Take control** / **Release control** toggle button, a status line with the hotkey hint, an admin-window note, and a hint under the preview that a black picture can be protected video or the lock screen. Warn "this is the display Display Manager is on" when the chosen monitor contains the main window. `showEvent` starts the grabber, `hideEvent` stops it and ends control. On `monitorsChanged`: re-resolve the chosen device; if gone, `end_control()` and `clear()`; else update the rect and the grabber target (pausing capture while a layout apply is in progress is not required, just survive it).
- [ ] **Step 4:** Run all tests: `.venv\Scripts\python -m pytest -v`; expect all PASS.
- [ ] **Step 5:** Run `run.bat`, open Remote View, pick a monitor, confirm the live image.

---

### Task 7: Docs and hardware verification (model: haiku)

**Files:**
- Modify: `README.md` (add Remote View row to the Features table; add `capture_service.py`, `input.py`, `hotkey.py`, `remote_map.py` and the new page/widget to the layout tree; add verification steps 1-8 from the spec's Verification section to the manual testing list)

- [ ] **Step 1:** Make the README edits above, keeping the existing table and list styles.
- [ ] **Step 2:** With the user at the machine, run the 8 manual checks from the spec; record each as pass/fail in the final message. Mixed-DPI check (step 8) is mandatory; if clicks land off, report it, do not guess a fix.
