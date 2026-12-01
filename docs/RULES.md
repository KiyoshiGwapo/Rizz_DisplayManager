# Rules

## Code
1. Windows 10/11 and Linux (X11 full, Wayland read-only). Anything that calls the OS lives in `services/`; UI never calls the OS directly.
2. Display edits stay *pending* until Apply; every apply goes through `SafeApplier` (snapshot, countdown, revert).
3. No simulation: the app changes the real configuration.
4. All ctypes declarations (argtypes/restype/structs) live in `services/windows/native.py`.
5. Pure logic goes in `utils/` or `models/` with no Qt or Windows imports where possible.

## Remote View safety
6. Every exit from control mode runs the same cleanup, and it must never raise: stop the timer, unregister the
   Space hotkey, `ClipCursor(NULL)`, restore the saved cursor position.
7. No input is injected (no `SendInput`), so the app cannot leave a mouse button stuck. While controlling, the
   user's real mouse and keyboard act natively on the target monitor.
8. Coordinates for `GetCursorPos`, `SetCursorPos` and `ClipCursor` are physical pixels, not Qt logical. The clip
   rectangle is the target monitor's rect. The timer re-applies the clip, because Windows drops it on activation
   changes (Ctrl+Alt+Del, focus changes).
9. Control is left with **Space alone** (no modifiers): a global hotkey registered before control starts. If Space
   cannot be reserved, control does not start. While controlling, Space is consumed system-wide and cannot be
   typed, and there is no on-screen release button (user decision, 2026-11-19).
10. Capture only runs while the Remote View page is visible.

## Testing
11. Tests never move the real mouse, call the real `ClipCursor`, or register a real hotkey. Patch `winput` and
    `GlobalHotkey`.
12. Run `.venv\Scripts\python -m pytest tests -q` before saying work is done; report failures plainly.
13. Hardware behaviour needs a manual check; do not claim it works until the user (or a hardware run) confirms.

## Process
14. Design before building: spec, then plan, then tasks (`docs/superpowers/`).
15. Do not `git init`, push, or install global software without asking.
16. Keep `docs/TASK.md` and `docs/MEMORY.md` current.
