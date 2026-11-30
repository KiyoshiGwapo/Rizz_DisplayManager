# Plan: Remote View capture-mode control

Spec: `docs/superpowers/specs/2026-11-19-remote-view-capture-mode-design.md`

## Task 1 — services and mapping (haiku)
- `services/windows/native.py`: declare `ClipCursor` (argtypes `[POINTER(wt.RECT)]`, restype BOOL); reuse
  existing RECT struct if present.
- `services/windows/input.py`: keep `get_cursor_pos`, `set_cursor_pos`; add `clip_cursor(x, y, w, h)` and
  `unclip_cursor()` (ClipCursor(None)). Remove the SendInput mouse functions listed in the spec.
- `services/windows/hotkey.py`: `GlobalHotkey(modifiers=MOD_NOREPEAT, vk=VK_SPACE)` constructor params;
  default is Space with no modifiers. Update module docstring.
- `utils/remote_map.py`: add `monitor_to_widget(px, py, ww, wh, mx, my, mw, mh) -> (x, y) | None` (None when
  point outside monitor), inverse of `widget_to_monitor`.
- Tests: update `tests/test_input.py` (drop injection tests, add clip tests with patched user32), add
  round-trip tests for `monitor_to_widget` in `tests/test_remote_map.py`.

## Task 2 — widget and page (sonnet)
- Rewrite control in `ui/widgets/remote_view_widget.py` per spec: `begin_control(point=None) -> bool`,
  `end_control()` cleanup, clip timer, cursor overlay, preview left click enters control.
- `pages/remote_view_page.py`: status texts mention Space; failed-registration message.
- Tests: rewrite `tests/test_control_mode.py`, adjust widget/page tests. Patch `winput` and `GlobalHotkey`.

## Task 3 — docs (haiku)
- RULES 6, 7, 9; PRD Remote View rows; ARCHITECTURE/DESIGN mentions; MEMORY entry; TASK update; README.
