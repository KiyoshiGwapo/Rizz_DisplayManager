# Display Manager

A small PySide6 control panel for the monitors connected to a Windows 10/11 PC or a Linux desktop.
It changes the **real** display configuration (no simulation).

## Install and run

```bat
run.bat
```

`run.bat` creates a `.venv`, installs `requirements.txt` the first time, then starts the app.
`pip install -r requirements.txt` now also installs `mss` (screen capture for Remote View).
Manual route: `setup.bat`, then `.venv\Scripts\python main.py`.
Requires Python 3.10+.

## Linux

```bash
chmod +x run.sh    # once, if the file is not executable
./run.sh
```

`run.sh` creates `.venv`, installs `requirements.txt` (which adds `python-xlib` on Linux), then starts the app.

- **X11 session:** everything works (detect, apply, extend, duplicate, primary, resolution, Remote View).
  Screens are changed with `xrandr`, so it must be installed.
- **Wayland session:** the app starts and lists the screens, but cannot change them. Use your system's Display
  settings, or log in with an X11 session.
- **Remote View on Linux:** the pointer is kept on the target screen by pulling it back on every tick (a soft
  clip), not a hard lock. Space still releases control.

## Connections page

**Connections** is a guided "Connect a TV" helper for a laptop whose picture does not reach the TV.
It reads the current state and says what is wrong in plain words:

- No TV found yet (cable, TV input, and port checklist; **Look for screens again**; **Cast wirelessly**).
- The TV is plugged in, but the laptop is not sending it a picture (**Show same picture on TV**,
  **Use TV as second screen**, **TV only**).
- **My TV says No signal**: the helper offers **Fix 'No signal'**, which sets the TV to 1920×1080 at 60 Hz
  (or the closest size it accepts).
- The TV is working (**Sound settings** opens your system's sound settings; the app does not switch audio).

Every display change asks for confirmation and shows the revert countdown, like the other pages.
The page also lists every screen with how it is connected (HDMI, DisplayPort, USB adapter, wireless, built-in).
On Wayland the page shows its state as read-only.

## Features

| Area | What it does | Windows API |
|---|---|---|
| Overview | Cards for every monitor: number, model, resolution, primary, active/inactive/disconnected. Mode buttons: Extend, Duplicate, Show only on Display N | `SetDisplayConfig` (topology), `ChangeDisplaySettingsEx` |
| Display Settings | Resolution, refresh rate, orientation, set primary, identify. Only modes the hardware reports are listed | `EnumDisplaySettingsEx`, `ChangeDisplaySettingsEx` |
| Display Arrangement | Drag monitors; edges snap so displays stay adjacent | `ChangeDisplaySettingsEx` (position) |
| Safety | Confirmation before changes, countdown dialog (5–60 s, default 15), auto-revert, Revert button | `QueryDisplayConfig` / `SetDisplayConfig` snapshot and restore, with a GDI fallback |
| Live Wall | Live thumbnails (about 5 fps) of every active monitor. Click a tile to open Remote View on that monitor | `mss` screen capture |
| Connections | Guided "Connect a TV" helper with plain-language status and one-click fixes; list of every screen and how it is connected | `SetDisplayConfig` / `ChangeDisplaySettingsEx` (Windows), `xrandr` (Linux X11) |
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
    display_service.py          DisplayService base, Snapshot, create_display_service() (UI talks only to this)
    input_service.py            cursor and clip facade (Windows or Linux)
    hotkey.py                   Space release hotkey facade (Windows or Linux)
    system_links.py             opens Cast and Sound settings
    capture_service.py          mss screen capture for Remote View and Live Wall (MultiGrabber)
    errors.py                   DisplayError (user-readable messages)
    windows/backend.py          WindowsDisplayService
    windows/native.py           ctypes structs + function bindings
    windows/gdi.py              EnumDisplayDevices / ChangeDisplaySettingsEx wrappers
    windows/displayconfig.py    QueryDisplayConfig / SetDisplayConfig wrappers
    windows/input.py            cursor get/set and ClipCursor (no input injection)
    windows/hotkey.py           RegisterHotKey global release hotkey (Space)
    linux/backend.py            LinuxDisplayService (X11 full; Wayland read-only)
    linux/session.py            session detection (Wayland, X11, headless)
    linux/xrandr.py             xrandr query parser and layout commands
    linux/sysfs.py              read-only screen list from /sys/class/drm
    linux/input.py, linux/hotkey.py   python-xlib pointer and Space hotkey
  pages/                        Overview, Display Settings, Arrangement, About
    live_wall_page.py           Live Wall page (thumbnails of all active monitors)
    remote_view_page.py         Remote View page
    connections_page.py         Connections page (Connect a TV helper, screen list)
  ui/                           main window, sidebar, theme, dialogs, widgets
    widgets/remote_view_widget.py  live preview and input capture
  utils/                        geometry (snapping), paths, settings
    remote_map.py               preview <-> target coordinate mapping
    connection_kind.py          screen kind from connection type (HDMI, DisplayPort, ...)
    connection_doctor.py        Connect a TV diagnosis (pure logic)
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
19. **Connections, HDMI TV (Windows):** plug in the TV and check each state: no TV found, plugged in but picture off,
    "My TV says No signal", working. Try each fix (Show same picture on TV, Use TV as second screen, TV only,
    Fix 'No signal', Look for screens again), confirm, and check the TV; every fix must show the revert countdown.
    Sound settings opens the Sound page without changing the audio device.
20. **Linux X11:** detect the screens, apply a change (confirm, then Keep), and run Remote View on an extended screen.
21. **Linux Wayland:** the app starts, lists the screens, and shows that changes are not possible.

## Packaging

`build_exe.bat` builds `dist\DisplayManager\DisplayManager.exe` with PyInstaller (resource paths already handle the bundled layout).

## Known limits

- A monitor that is connected but switched off may not be listed until Windows reports it; use *Extend* to wake it.
- Orientation support depends on the GPU driver; unsupported changes are rejected and rolled back.
