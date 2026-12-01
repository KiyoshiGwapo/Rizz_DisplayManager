# Project Structure

```
CLAUDE.md                          instructions for Claude Code
README.md                          user docs and manual test checklist
main.py                            entry point
diagnose.py                        read-only dump of what the OS reports (Windows or Linux)
run.bat / setup.bat / build_exe.bat  Windows scripts
run.sh                             Linux script (venv, install, run; chmod +x once)
requirements.txt                   PySide6, mss, python-xlib (Linux only)
requirements-dev.txt               pytest
displaymanager/
  app.py                           QApplication bootstrap, global excepthook, create_display_service()
  state.py                         shared state + pending (unapplied) edits
  models/display.py                Monitor, MonitorConfig, Layout, Orientation, Capabilities
  services/
    display_service.py             DisplayService (abstract base: show_only, set_safe_mode, validation), Snapshot, create_display_service()
    input_service.py               cursor get/set, clip/unclip facade (Windows or Linux)
    hotkey.py                      GlobalHotkey facade (Windows or Linux)
    system_links.py                open Cast / Sound settings (Windows ms-settings, Linux desktop tools)
    capture_service.py             ScreenGrabber (mss, worker thread) for Remote View; MultiGrabber (5 fps thumbnails) for Live Wall
    errors.py                      DisplayError
    windows/
      backend.py                   WindowsDisplayService (detect / apply / snapshot / restore / redetect)
      native.py                    ctypes structs + bindings (incl. cursor get/set, ClipCursor, hotkey-related)
      gdi.py                       EnumDisplayDevices / ChangeDisplaySettingsEx
      displayconfig.py             QueryDisplayConfig / SetDisplayConfig
      input.py                     cursor get/set, clip_cursor / unclip_cursor
      hotkey.py                    GlobalHotkey (Space release key)
    linux/
      backend.py                   LinuxDisplayService (X11 full; Wayland and headless read-only)
      session.py                   session detection (wayland / X11 / headless)
      xrandr.py                    xrandr --query parser and layout command builder
      sysfs.py                     read-only screen list from /sys/class/drm
      input.py                     python-xlib pointer query/warp; soft clip (pointer pulled back each tick)
      hotkey.py                    X11 Space hotkey (XGrabKey)
  pages/                           overview, settings, arrangement, live_wall_page.py (Live Wall), remote_view_page.py,
                                   connections_page.py (Connections), about
  ui/
    main_window.py, sidebar.py, theme.py, icons.py (inline-SVG icon set), safe_apply.py, confirm_dialog.py, identify_overlay.py
    widgets/                       arrangement_canvas, monitor_card, remote_view_widget
  utils/                           geometry (snapping), remote_map (preview<->monitor), connection_kind (HDMI, DisplayPort, ...),
                                   connection_doctor (Connect a TV diagnosis), paths, settings, logging_setup
  assets/styles/base.qss           stylesheet template
tests/                             pytest (conftest.py shared QApplication, offscreen); test_linux_*.py, test_connections_page.py,
                                   test_connection_doctor.py, test_platform.py
docs/                              this folder; superpowers/specs and superpowers/plans hold design and plan
.venv/                             local virtualenv (not part of the source)
```
