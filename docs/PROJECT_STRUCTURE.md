# Project Structure

```
CLAUDE.md                          instructions for Claude Code
README.md                          user docs and manual test checklist
main.py                            entry point
diagnose.py                        read-only dump of what Windows reports
run.bat / setup.bat / build_exe.bat
requirements.txt                   PySide6, mss
requirements-dev.txt               pytest
displaymanager/
  app.py                           QApplication bootstrap, global excepthook
  state.py                         shared state + pending (unapplied) edits
  models/display.py                Monitor, MonitorConfig, Layout, Orientation
  services/
    display_service.py             detect / apply / snapshot / restore
    capture_service.py             ScreenGrabber (mss, worker thread) for Remote View; MultiGrabber (5 fps thumbnails) for Live Wall
    errors.py                      DisplayError
    windows/
      native.py                    ctypes structs + bindings (incl. cursor get/set, ClipCursor, hotkey-related)
      gdi.py                       EnumDisplayDevices / ChangeDisplaySettingsEx
      displayconfig.py             QueryDisplayConfig / SetDisplayConfig
      input.py                     cursor get/set, clip_cursor / unclip_cursor
      hotkey.py                    GlobalHotkey (Space release key)
  pages/                           overview, settings, arrangement, live_wall_page.py (Live Wall), remote_view, about
  ui/
    main_window.py, sidebar.py, theme.py, icons.py (inline-SVG icon set), safe_apply.py, confirm_dialog.py, identify_overlay.py
    widgets/                       arrangement_canvas, monitor_card, remote_view_widget
  utils/                           geometry (snapping), remote_map (preview<->monitor), paths, settings
  assets/styles/base.qss           stylesheet template
tests/                             pytest (conftest.py shared QApplication, offscreen)
docs/                              this folder; superpowers/specs and superpowers/plans hold design and plan
.venv/                             local virtualenv (not part of the source)
```
