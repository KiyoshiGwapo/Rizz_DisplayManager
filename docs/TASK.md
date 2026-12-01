# Tasks

Last updated: 2026-12-01

## Done — Linux + Connections (196 tests pass)
Spec: `docs/superpowers/specs/2026-12-01-linux-and-connections-design.md`.
Plan: `docs/superpowers/plans/2026-12-01-linux-and-connections.md`.
- [x] Tasks 1–5: platform layer (`DisplayService` base, `WindowsDisplayService`, `LinuxDisplayService` X11 + read-only Wayland), Linux input and hotkey, `Connections` page (guided "Connect a TV" helper, screen list), `run.sh`, tests
- [x] Task 6: docs (RULES, CLAUDE, PROJECT_STRUCTURE, ARCHITECTURE, README, MEMORY, TASK)
- [ ] Manual: HDMI TV on Windows: each Connections state (no TV found, plugged in but picture off, "My TV says No signal", working)
- [ ] Manual: HDMI TV on Windows: each Connections fix (Show same picture, Use as second screen, TV only, Fix 'No signal', Look for screens again) confirms and shows the revert countdown
- [ ] Manual: Sound settings opens settings without switching audio; Cast wirelessly opens Cast settings
- [ ] Manual: Linux X11 detect, apply, and Remote View (soft clip keeps the pointer on the target)
- [ ] Manual: Linux Wayland starts and is read-only
- [ ] Manual (Windows): Duplicate mode with a TV shows on the Connections page as working

## Done — Live Wall (106 tests pass)
Spec: `docs/superpowers/specs/2026-11-26-live-wall-design.md`.
Plan: `docs/superpowers/plans/2026-11-26-live-wall.md`.
- [x] Task 1: `MultiGrabber` in `services/capture_service.py` (one thread, all active monitors, 5 fps, thumbnails max 640 px, failing monitor logged once) with tests
- [x] Task 2: Live Wall page (`pages/live_wall_page.py`), `RemoteViewPage.show_device`, sidebar wiring, tests
- [x] Task 3: docs (MEMORY, PROJECT_STRUCTURE, ARCHITECTURE, README)
- [ ] Manual: tiles are live on real hardware
- [ ] Manual: clicking a tile opens Remote View with that monitor selected
- [ ] Manual: CPU is acceptable with 3 or more monitors

## Done — Remote View
- [x] Coordinate mapping (`utils/remote_map.py`) with tests
- [x] SendInput wrappers (`services/windows/input.py`)
- [x] Screen grabber (`services/capture_service.py`, mss)
- [x] Preview widget and control mode (`ui/widgets/remote_view_widget.py`), global hotkey
- [x] Remote View page, sidebar and main window wiring
- [x] README update
- [x] Final review fixes (capture release, no end-on-focus-loss, cursor stays on target while button held,
      release only injected buttons, robust cleanup, HWHEEL direction, capture shutdown, INPUT union)
- [x] Click completion fix: always inject the button-up when a click ends (31 tests pass)

## Done — Remote View capture mode (64 tests pass)
Spec: `docs/superpowers/specs/2026-11-19-remote-view-capture-mode-design.md`.
Plan: `docs/superpowers/plans/2026-11-19-remote-view-capture-mode.md`.
- [x] Task 1: services and mapping (ClipCursor wrappers, Space hotkey, `monitor_to_widget`, remove SendInput mouse code, tests)
- [x] Task 2: widget and page (capture-mode control, clip timer, cursor overlay, preview click entry, page texts, tests)
- [x] Task 3: docs (RULES, PRD, ARCHITECTURE, DESIGN, README, MEMORY, TASK)

## Done — Error handling and logging (85 tests pass)
- [x] Rotating log (`%LOCALAPPDATA%\DisplayManager\logs\displaymanager.log`) plus console; `sys.excepthook` and `threading.excepthook` log and show one rate-limited dialog
- [x] Startup failures shown in a dialog with exit codes 2/3; capture failures reported to the Remote View page (control released)
- [x] Broader catches in control mode, SafeApplier, DisplayService.restore/detect, AppState.refresh (timer-safe), settings; tests in `tests/test_error_handling.py`
- [ ] Manual: confirm log file is written and a forced failure shows the dialog on real hardware

## Open — capture-mode manual verification (needs hardware)
- [ ] Take control: cursor appears on the target and in the preview; it cannot leave the target monitor
- [ ] Hover, click, double-click, drag, right-click, scroll and typing all work on the target
- [ ] Space releases: cursor returns to where it was; nothing stuck
- [ ] Leaving the page or unplugging the monitor while controlling releases the clip
- [ ] Mixed DPI: the preview cursor overlay sits on the real cursor position

## UI modernisation (done)
- [x] Icon set (`ui/icons.py`), icons on nav, theme toggle and main action buttons
- [x] Restyled `base.qss` and new theme tokens; `tests/test_icons.py`
- [ ] Visual check on real hardware / both themes by eye

## Backlog
- [ ] Switch `mss.mss()` to `mss.MSS()` (deprecation warning) once the minimum mss version allows
- [ ] Optional faster capture (DXGI / dxcam) behind `ScreenGrabber` if frame rate is poor on 4K
- [ ] Configurable exit hotkey
- [ ] Remember the last chosen monitor on the Remote View page
- [ ] `git init` so changes can be committed and reviewed by diff (needs the user's approval)
