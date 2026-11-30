# Display Manager

A small PySide6 control panel for the monitors connected to a Windows 10/11 PC.
It changes the **real** Windows display configuration (no simulation).

## Install and run

```bat
run.bat
```

`run.bat` creates a `.venv`, installs `requirements.txt` the first time, then starts the app.
`pip install -r requirements.txt` now also installs `mss` (screen capture for Remote View).
Manual route: `setup.bat`, then `.venv\Scripts\python main.py`.
Requires Python 3.10+.

## Features

| Area | What it does | Windows API |
|---|---|---|
| Overview | Cards for every monitor: number, model, resolution, primary, active/inactive/disconnected. Mode buttons: Extend, Duplicate, Show only on Display N | `SetDisplayConfig` (topology), `ChangeDisplaySettingsEx` |
| Display Settings | Resolution, refresh rate, orientation, set primary, identify. Only modes the hardware reports are listed | `EnumDisplaySettingsEx`, `ChangeDisplaySettingsEx` |
| Display Arrangement | Drag monitors; edges snap so displays stay adjacent | `ChangeDisplaySettingsEx` (position) |
| Safety | Confirmation before changes, countdown dialog (5–60 s, default 15), auto-revert, Revert button | `QueryDisplayConfig` / `SetDisplayConfig` snapshot and restore, with a GDI fallback |
| Live Wall | Live thumbnails (about 5 fps) of every active monitor. Click a tile to open Remote View on that monitor | `mss` screen capture |
| Remote View | Live picture of one extended display inside the app. **Take control** (or click the picture) moves the real cursor onto that display and locks it there; hover, click, drag, scroll and type work with the real mouse and keyboard. Press **Space** to release (Space cannot be typed while controlling). Admin windows need the app to run as admin | `mss` screen capture, `SetCursorPos` / `ClipCursor`, `RegisterHotKey` (Space) |

Edits on Display Settings and Arrangement are *pending* until you press **Apply Changes**; **Cancel** discards them.
Mode buttons ask for confirmation, apply immediately, then show the countdown.

If a screen stays black: wait for the countdown, or press **Win + P**.

## Project layout

```
main.py                         entry point
diagnose.py                     read-only dump of what Windows reports
requirements-dev.txt            development dependencies (pytest)
tests/                          pytest suite; run with .venv\Scripts\python -m pytest tests
displaymanager/
  app.py                        QApplication bootstrap
  state.py                      shared state + pending (unapplied) edits
  models/display.py             Monitor, MonitorConfig, Layout, Orientation (plain data)
  services/
    display_service.py          detect / apply / snapshot / restore (UI talks only to this)
    capture_service.py          mss screen capture for Remote View and Live Wall (MultiGrabber)
    errors.py                   DisplayError (user-readable messages)
    windows/native.py           ctypes structs + function bindings
    windows/gdi.py              EnumDisplayDevices / ChangeDisplaySettingsEx wrappers
    windows/displayconfig.py    QueryDisplayConfig / SetDisplayConfig wrappers
    windows/input.py            cursor get/set and ClipCursor (no input injection)
    windows/hotkey.py           RegisterHotKey global release hotkey (Space)
  pages/                        Overview, Display Settings, Arrangement, About
    live_wall_page.py           Live Wall page (thumbnails of all active monitors)
    remote_view_page.py         Remote View page
  ui/                           main window, sidebar, theme, dialogs, widgets
    widgets/remote_view_widget.py  live preview and input capture
  utils/                        geometry (snapping), paths, settings
    remote_map.py               preview <-> target coordinate mapping
  assets/styles/base.qss        stylesheet template (dark/light tokens)
```

## Testing and verification (manual)

Display changes need real hardware, so verify on your machine. Keep a second way to see a screen.

1. `python diagnose.py` — lists monitors, status, resolution, supported modes (changes nothing).
2. **Detection:** Overview shows every connected monitor with the right number/model/resolution; the primary has a *Primary* tag. Compare with *Settings → System → Display*.
3. **Arrangement:** drag Display 2 to the other side or above/below, press Apply Changes, click **Keep changes**. Confirm in Windows Display settings that the layout matches.
4. **Extend / Duplicate:** click each, confirm, check the screens, keep. Duplicate should mirror; Extend should give separate desktops.
5. **Show only on N:** confirm only that display stays on; switch back with Extend.
6. **Primary:** select a display, *Make this my main display*, Apply; taskbar moves to it.
7. **Resolution / refresh / orientation:** change each, Apply, Keep. Check in *Advanced display*.
8. **Rollback:** make any change and do not click anything — after the countdown the old settings return. Also test the **Revert** button.
9. **Hot-plug:** unplug a monitor while the app runs — its card turns *Disconnected*, no crash; replug and it returns.
10. **Identify:** numbers appear on each physical screen for ~2.5 s.
11. **Remote View preview:** the preview matches the extended display live.
12. **Remote View hover/click:** hover and click buttons on the target display.
13. **Remote View drag/scroll:** drag a window and scroll a page on the target.
14. **Remote View typing:** click a text box on the target, then type on the physical keyboard.
15. **Remote View corners:** click the far corners of the preview; they land on the matching corners of the target.
16. **Remote View exits:** during a drag, release with Space, and also leave the page and unplug the monitor; the cursor returns to where it was and no mouse button is stuck.
17. **Remote View after resolution change:** change resolution, return to Remote View, and confirm the mapping is still right.
18. **Remote View mixed DPI:** with mixed scaling (e.g. 100% + 150%), clicks still land correctly.

## Packaging

`build_exe.bat` builds `dist\DisplayManager\DisplayManager.exe` with PyInstaller (resource paths already handle the bundled layout).

## Known limits

- A monitor that is connected but switched off may not be listed until Windows reports it; use *Extend* to wake it.
- Orientation support depends on the GPU driver; unsupported changes are rejected and rolled back.
