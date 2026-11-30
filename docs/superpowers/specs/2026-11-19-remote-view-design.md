# Remote View: control an extended display from inside Display Manager

Date: 2026-11-19 · Status: draft, awaiting approval · Nothing built yet

## Intent and why
The user works on their main screen with Display Manager open. Today, to click
anything on an extended display they must physically move the mouse there.
They want a live picture of the extended display **inside the app** and full
control of it from that picture: hover, click, drag, scroll and typing. They
chose this because they want to stay where they are while operating the other
screen.

## Goals
- New sidebar page **Remote View** showing a live image of one chosen active monitor
  (picker if there are several).
- Mouse on the picture maps to the real monitor: move/hover, left/right/middle click,
  double-click, drag, wheel scroll (vertical and horizontal).
- Typing works: a click focuses the real window on that display, so the physical
  keyboard types into it.
- Real cursor behaviour: it jumps to the target spot during an action and snaps
  back to where it was in the preview afterwards.
- Safe: always a way out, and no stuck mouse buttons.

## Non-goals
- Not a remote desktop over a network. Local displays only.
- No audio, clipboard sync, or file transfer.
- No control of elevated (admin) windows unless Display Manager itself runs as admin.
  Windows blocks it; the page shows a note instead of failing silently.
- No touch/pen injection (considered and rejected, see Approaches).

## Anti-goals (a failure even if it technically works)
- Mouse button left held down after the user leaves or the app loses focus.
- User trapped in control mode with no exit.
- Preview so laggy that dragging is unusable.
- Clicks landing on the wrong spot (wrong monitor, wrong scale).

## Constraints
- Existing stack: Python + PySide6 + ctypes Windows bindings
  (`services/windows/native.py`, `gdi.py`). UI talks only to services; pages live in
  `pages/`, registered in `ui/main_window.py` and `ui/sidebar.py`.
- `Monitor` already carries `x, y, width, height` in virtual-desktop pixels. That is
  the source of truth for coordinate mapping.
- Windows 10/11 only. Current dependency is PySide6 only.
- Input is injected with `SendInput`, which needs the process to be DPI-aware so that
  coordinates are physical pixels (builder must verify the app's DPI awareness).

## Approaches considered
1. **Real mouse + keyboard injection (CHOSEN).** Replay preview events as real input
   via `SendInput`; cursor jumps and returns; hover works; keyboard follows the
   focused target window. Most compatible, least code.
2. **Touch injection** (`InjectTouchInput`). Cursor never moves, but no hover, apps
   treat it as touch, and typing still needs focus. Rejected.
3. Capture method alternatives: `mss` (simple, ~20-30 fps) vs DXGI/`dxcam` (faster,
   more fragile dependency). **Chosen: `mss`**, behind a small `ScreenGrabber`
   interface so DXGI can be swapped in later if the frame rate disappoints.

## Design
**Layers (follows existing structure)**
- `services/windows/input.py`: `SendInput` wrappers: move_abs, button down/up, wheel,
  hwheel. Absolute coords normalised to the virtual desktop (0-65535 across
  `SM_*VIRTUALSCREEN`). `release_all()` sends up events for every button.
- `services/capture_service.py`: `ScreenGrabber` (mss) grabs one monitor rect on a
  timer worker thread and emits `QImage` frames; downscales to the preview size;
  adaptive FPS (target 24, drops if grabbing is slow).
- `pages/remote_view_page.py` + `ui/widgets/remote_view_widget.py`: the page, a monitor
  picker, the preview widget, and a status/help line.
- Mapping: widget point -> fraction of the letterboxed image -> monitor px
  (`mon.x + fx*mon.width`, same for y). Clicks in the letterbox bars are ignored.

**Behaviour**
- Preview is view-only until the user presses **Take control** (button or click on
  the preview). Then the border turns accent colour and the status line says how to exit.
- While controlling: mouse move/press/release/wheel forward immediately; before each
  action the real cursor position is saved, and restored into the preview after the
  button is released (not during a drag).
- Exit control: **Release control** button, `Ctrl+Alt+Home` global hotkey
  (`RegisterHotKey`, works even when focus is on the target window), leaving the
  page, switching monitor, app deactivating, or the monitor being unplugged.
  Every exit path calls `release_all()`.
- Preview of the monitor the app window is on would show an infinite-mirror; it is
  allowed but flagged "this is the display Display Manager is on".
- Black frames (DRM video, secure desktop) are shown as is; a hint explains why.
- Stops capturing when the page is not visible (no idle CPU cost).
- Display layout changes (apply/revert) pause capture and re-resolve the monitor
  rect from `AppState` afterwards.

## Left to the builder (marked as my calls)
- Exact FPS, preview scaling quality, and thread vs timer capture loop.
- Whether the hotkey is configurable (my call: fixed for v1).
- Drag smoothing/throttle of mouse-move events (my call: coalesce to the frame rate).
- Placement in the sidebar (my call: after Arrangement, before About).
- Right-click/context menu, middle-click and horizontal scroll details.

## Verification (manual, needs real hardware like the rest of the app)
1. Preview matches the extended display; moving a window there shows live.
2. Hover shows tooltips/highlights on the target; clicking buttons works.
3. Drag a window across the target display; drag a selection; wheel scroll a page.
4. Click a text box on the target, then type on the physical keyboard.
5. Click the far corners of the preview: they land on the matching corners.
6. Every exit path leaves no stuck button (hold a drag, press hotkey).
7. Change resolution via Display Settings, return to Remote View: mapping still correct.
8. Run on a mixed-DPI setup (e.g. 100% + 150%): clicks still land correctly.

## Open risks
- DPI scaling on mixed-DPI monitors (verification step 8).
- `mss` frame rate on 4K targets may need a lower preview scale.
