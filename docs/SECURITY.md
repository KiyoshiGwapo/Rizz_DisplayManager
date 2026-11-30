# Security

## What the app can do
- Change display configuration (resolution, layout, mode) for the local machine.
- Remote View: capture the screen contents of a chosen monitor, move the real cursor onto it and confine it there
  with `ClipCursor` while the user controls it. No mouse or keyboard input is injected.
- Register one global hotkey, `Space` (no modifiers), only while controlling.

## Data handling
- Screen frames live in memory only. They are never written to disk, logged or sent over a network.
- The app has no network code and no accounts, tokens or secrets.
- Settings stored locally are limited to theme and similar preferences (`utils/settings.py`).

## Cursor capture (Remote View control)
- No `SendInput`: the user's own physical mouse and keyboard drive the target display natively. The app only calls
  `SetCursorPos` and `ClipCursor` as the current user.
- Capture happens only after the user presses **Take control** (or clicks the preview) and the page is visible.
- The Space hotkey is registered before the cursor is locked; if it cannot be registered, control does not start.
  While controlling, Space is consumed system-wide (it cannot be typed) — a user decision.
- Safe exits: Space, leaving the page, changing monitor, unplug, closing the app. Cleanup unclips and restores the
  cursor and never raises. Ctrl+Alt+Del also drops the clip (Windows behaviour).
- The app does not read or log keystrokes.

## Risks and mitigations
| Risk | Mitigation |
|---|---|
| Screen contents of a monitor are visible in the app | Frames stay in memory; capture stops when the page is hidden |
| Mouse trapped on the target display | Space registered before locking; cleanup on every exit path never raises; Ctrl+Alt+Del drops the clip |
| Another app owns Space as a hotkey | Control does not start; the page says why |
| Black screen after a display change | Countdown dialog with auto-revert; Win+P as manual fallback |
| Running elevated | Not required; only needed to control admin windows, at the user's choice |

## Rules for changes
- Do not add network access, telemetry or screen-recording features without a design review.
- Do not store captured frames.
- Keep the app runnable as a standard (non-admin) user.

## Reporting
Single-user local tool. Report problems to the maintainer who owns this folder.
