# Remote View: capture-mode control (replaces jump-and-return injection)

Date: 2026-11-19 · Status: approved by the user ("go build") · Supersedes the control part of
`2026-11-19-remote-view-design.md`

## Intent and why
Take control should feel like the extended display has its own mouse cursor inside the preview, like a
VM window that captures the mouse. The old approach replayed preview events with `SendInput` and made the
real cursor jump to the target and back; clicks, drags and hover were unreliable.

## Approaches
1. **Capture mode (CHOSEN).** Move the real cursor onto the target monitor and lock it there with
   `ClipCursor`. The user's physical mouse drives it natively; the preview draws the cursor position.
   No injected input at all, so hover/click/drag/double-click/scroll/typing behave natively and no
   button can get stuck.
2. Drawn pointer + keep injection: cosmetic only, jumping and unreliability remain. Rejected.
3. Pen injection as a second pointer: poor scroll/right-click, apps treat pen drags as scroll. Rejected.

## User decisions
- Unlock key is **Space alone** (no modifiers). While controlling, Space is consumed system-wide and cannot
  be typed; the user accepted this.
- No on-screen release chip on the target. Space is the only way out while captured (plus the automatic
  exits below). This replaces RULES 9's `Ctrl+Alt+Home` + visible button.

## Behaviour
- **Enter control**: the *Take control* button (cursor goes to the centre of the target monitor) or a
  left click on the preview image (cursor goes to the matching point). Letterbox clicks are ignored.
- Enter sequence: register Space hotkey **first**; if registration fails, do not enter, show
  "Space could not be reserved as the release key; control not started." Then save cursor position,
  `SetCursorPos` to the target point, `ClipCursor` to the monitor rect, start a ~30 ms timer.
- **Timer while controlling**: re-apply `ClipCursor` (Windows drops the clip on activation changes,
  Ctrl+Alt+Del, etc.); repaint the preview overlay.
- **Cursor overlay**: whenever the real cursor is inside the shown monitor rect (controlling or not), the
  preview draws a small arrow cursor at the mapped point (`monitor_to_widget`, inverse of
  `widget_to_monitor`). Capture (mss) does not include the cursor, so this is the only cursor shown. A
  light ~30 ms poll of `GetCursorPos` while the page is visible keeps it moving when not controlling.
- **Exit control** (Space hotkey, page hidden, monitor switched/removed/geometry changed, widget closed,
  toggle button): one cleanup that never raises: stop timer, unregister hotkey, `ClipCursor(NULL)`,
  restore saved cursor position.
- Preview mouse events no longer inject anything. All `SendInput` mouse code becomes unused and is removed
  (`move_abs`, `button`, `wheel`, `release_all`, `normalize_abs`, `physical_down`, `release_capture`), with
  its tests. ctypes structs in `native.py` may stay.
- Coordinates are physical pixels (GetCursorPos/SetCursorPos/ClipCursor), as before.

## Left to the builder
Arrow shape/colour (theme accent outline on dark fill is fine), poll interval, exact status texts.

## Manual verification
1. Take control: cursor appears on target and in the preview; cannot leave the target monitor.
2. Hover, click, double-click, drag, right-click, scroll, type all work on the target.
3. Space releases: cursor returns to where it was; nothing stuck.
4. Leaving the page / unplugging the monitor while controlling releases the clip.
5. Mixed DPI: preview cursor overlay sits on the real cursor position.
