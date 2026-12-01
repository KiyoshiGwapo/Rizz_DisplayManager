# Project Memory

A running log of decisions and lessons that are not obvious from the code. Newest first.

## 2026-12-01 — Linux support and Connections
- **Decision**: backend split. `DisplayService` is the platform-neutral base; `WindowsDisplayService` (`services/windows/backend.py`) and `LinuxDisplayService` (`services/linux/`) implement it. `create_display_service()` picks by `sys.platform`.
- **Wayland read-only**: Wayland (and headless) lists screens from `/sys/class/drm` and cannot change them. Every change raises `DisplayError` with one plain reason. Per-desktop D-Bus APIs (GNOME, KDE) were rejected as too large for the gain.
- **X11**: full support via `xrandr` (one call applies a whole layout) and python-xlib for the pointer. Remote View on Linux uses a soft clip (the pointer is pulled back each tick), because X11 has no global clip.
- **Connections = guided helper (approach A)**: live diagnosis, one-click fixes, checklist, and a screen list. Rejected: buttons only (the friend cannot tell what is wrong) and a background auto-fixer (changes screens without consent, breaks rule 2).
- **Sound opens settings only**: the Sound button opens system sound settings and never switches the audio device.
- **Placement**: Connections sits before About (sidebar: Overview 0, Settings 1, Arrangement 2, Live Wall 3, Remote View 4, Connections 5, About 6), so existing indices stay.
- **Fixes**: every display fix from Connections goes through confirm + `SafeApplier` (snapshot, countdown, revert).
- Spec: `docs/superpowers/specs/2026-12-01-linux-and-connections-design.md`. Plan: `docs/superpowers/plans/2026-12-01-linux-and-connections.md`.

## 2026-11-26 — Live Wall
- **Decision**: one `MultiGrabber` (5 fps, one worker thread, all active monitors, thumbnails max 640 px) instead of one 24 fps `ScreenGrabber` per monitor. Capture runs only while the Live Wall page is visible.
- **Why**: per-monitor 24 fps grabbers multiply CPU cost with each monitor. Thumbnails do not need full frame rate.
- **Tiles**: reused across page switches unless the monitor list changes, so returning to the page does not rebuild them.
- **Failures**: a monitor that keeps failing is logged once, not on every frame.
- **Nav order**: Overview 0, Display Settings 1, Display Arrangement 2, Live Wall 3, Remote View 4, About 5. Code that used the old Remote View index must use 4.
- Spec: `docs/superpowers/specs/2026-11-26-live-wall-design.md`.

## 2026-11-19 — Remote View capture mode
- **Decision**: control is now capture mode. The real cursor is moved onto the target monitor and locked there with `ClipCursor`; the physical mouse and keyboard act natively; the preview draws the cursor position. Nothing is injected. This supersedes the injection bullets in the section below.
- **Why**: injection was unreliable (clicks, drags and hover did not behave like real input) and the cursor visibly jumped to the target and back. Windows has only one cursor, so an injected second pointer could never feel native. Capture mode makes every app behave normally, and no button can get stuck because the app sends no input.
- **Rejected alternatives**: a drawn pointer plus keeping injection (cosmetic only, jumping remains); pen injection as a second pointer (poor scroll and right-click, apps treat pen drags as scroll).
- **Release key (user decision)**: Space alone, no modifiers, and no on-screen release chip. Replaces `Ctrl+Alt+Home`. While controlling, Space is consumed system-wide and cannot be typed; the user accepted this. If Space cannot be reserved as a hotkey, control does not start.
- **Entry points**: the Take control button (centre of the target) or a left click on the preview (matching point). Letterbox clicks are ignored.
- **Consequence**: `SendInput` mouse code (`move_abs`, `button`, `wheel`, `release_all`, `normalize_abs`, `physical_down`, `release_capture`) is removed with its tests.
- Spec: `docs/superpowers/specs/2026-11-19-remote-view-capture-mode-design.md`.

## 2026-11-19 — Remote View
- **Feature**: live preview of an extended display inside the app with real mouse control; typing works because a click focuses the target window.
- ~~**Input approach**: real mouse injection (`SendInput`), not touch injection. Reason: hover works and every app behaves normally; cost is the cursor visibly jumping to the target.~~ *Superseded by capture mode.*
- **Capture**: `mss` on a worker thread, behind `ScreenGrabber` so DXGI can replace it later.
- ~~**Cursor rule (changed after review)**: the cursor stays on the target while a button is held (drag works natively with the user's hand), then returns to the preview after release. Wheel and hover restore immediately. The original idea of restoring after every event broke drags.~~ *Superseded by capture mode.*
- **Focus rule (changed after review)**: losing app focus does not end control, because clicking the target activates it on purpose.
- ~~**Click bug and fix**: a fast real click can end before Qt handles the press, so the target got a down with no up. Fix: always inject the button-up at the end of a click (a redundant up is ignored by Windows).~~ *Superseded by capture mode (no injection).*
- ~~**Stuck-button safety**: a 30 ms timer watches the physical button with `GetAsyncKeyState`; `release_all()` releases only buttons the app pressed (an unconditional release popped context menus).~~ *Superseded by capture mode (no injection, so no stuck buttons from the app).*
- **Qt quirks**: Qt's Windows backend reverses horizontal wheel `angleDelta().x()`; double-click is delivered as press, release, dblclick, release, so aliasing it to press is correct; keep a reference to a capture thread that fails to stop in time or Qt aborts.
- **Tests**: pytest offscreen with one shared `QApplication` (`tests/conftest.py`) because a `QGuiApplication` created first breaks widget tests. Use `python -m pytest`.
- **Process**: built via subagents per task (haiku for small tasks, sonnet for Windows/UI tasks, opus for the final review). No git repo, so no commits.

## 2026-11-26 — Error handling
- **Logging**: `utils/logging_setup.py`; logger tree `displaymanager.*`. Unhandled exceptions are logged, and one dialog shows per 5 s (the 2.5 s refresh timer would otherwise spam dialogs). Dialogs are skipped for non-GUI threads.
- **Capture**: worker emits `failed` after start failure or 30 consecutive failed grabs; `ScreenGrabber` stops itself so the page can restart it; the page releases control.
- **Control mode**: `end_control` always emits `controlChanged(False)` (try/finally); `begin_control`/clip tick catch any Exception, not only OSError.
- **State**: `AppState.refresh` never raises (runs from a timer).

- **UI look**: icons are inline SVG rendered via QtSvg (no files, no new dependency); icon buttons carry a property and are re-tinted centrally on theme change. Behaviour and objectNames unchanged.

## Known unknowns
- Real-hardware behaviour of hover, drag and mixed DPI has not been confirmed (see `docs/TASK.md`).
