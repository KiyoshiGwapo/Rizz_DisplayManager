# Architecture

## Layers
```
UI (pages/, ui/)  ->  AppState (state.py)  ->  DisplayService (services/)  ->  Windows APIs (services/windows/)
```
- **UI** never calls Windows directly. Pages read from `AppState` and edit the *pending* layout.
- **AppState** holds monitors, the pending (unapplied) layout, selection and theme; emits Qt signals
  (`monitorsChanged`, `pendingChanged`, `selectionChanged`, `themeChanged`, `message`).
- **Services** wrap Windows: `display_service.py` (detect / apply / snapshot / restore),
  `windows/gdi.py` (EnumDisplayDevices, ChangeDisplaySettingsEx), `windows/displayconfig.py`
  (QueryDisplayConfig / SetDisplayConfig), `windows/native.py` (all ctypes structs and bindings).
- **Models** (`models/display.py`) are plain data: `Monitor`, `MonitorConfig`, `Layout`, `Orientation`.

## Display change flow
Edit -> pending layout -> Apply Changes -> confirm -> `SafeApplier` snapshots current config, applies,
shows countdown -> user keeps or it auto-reverts. A background timer (2.5 s) and Qt screen signals refresh state.

## Remote View
```
ScreenGrabber (QThread, mss) --QImage frames--> RemoteViewWidget --draws cursor overlay--> preview
                                                      |
                                          remote_map (letterbox + mapping)
RemoteViewWidget.begin_control --> winput (SetCursorPos, ClipCursor) --> real cursor locked to the target monitor
GlobalHotkey (RegisterHotKey, Space) --triggered--> RemoteViewWidget.end_control
RemoteViewPage: monitor picker, Take control / exit, status line, wires AppState.monitorsChanged
```
- `utils/remote_map.py`: `fit_rect` (letterbox), `widget_to_monitor` (preview point to virtual-desktop pixel, `None` in the bars) and `monitor_to_widget` (the inverse, used to draw the cursor on the preview).
- `services/windows/input.py`: cursor get/set in physical pixels, `clip_cursor(x, y, w, h)` and `unclip_cursor()`. No input is injected; `SendInput` is not used for the mouse.
- `services/capture_service.py`: worker thread creates its own `mss` object; frames are downscaled (long side <= 1280) and delivered by queued signal; slow grabs are skipped, never queued.
- `services/windows/hotkey.py`: `GlobalHotkey` (Space, no modifiers by default) through `RegisterHotKey` plus a native event filter.

### Capture mode (control mechanics)
1. Enter control (Take control button: centre of the target; left click on the preview: the matching point). Register the Space hotkey first; if that fails, control does not start. Then save the cursor position, `SetCursorPos` to the target point, `ClipCursor` to the monitor rect, and start a ~30 ms timer.
2. While controlling, the timer re-applies `ClipCursor` and repaints the preview.
3. The preview draws an arrow at the real cursor position whenever it is inside the shown monitor, controlling or not. Capture does not include the cursor.
4. Exit control (Space, page hidden, monitor switched/removed/geometry changed, widget closed, toggle): one never-raising cleanup. Stop the timer, unregister the hotkey, `ClipCursor(NULL)`, restore the saved cursor position.
5. Losing app focus does **not** end control (clicking the target activates it, by design).

## Live Wall
```
MultiGrabber (one worker thread, mss, 5 fps, thumbnails <= 640 px) --frames--> LiveWallPage tiles
LiveWallPage tile click --> RemoteViewPage.show_device(device) --> Remote View with that monitor selected
```
- `services/capture_service.py`: `MultiGrabber` captures every active monitor on one thread. It runs only while `pages/live_wall_page.py` is visible.
- Tiles are reused across page switches unless the monitor list changes. A monitor that keeps failing is logged once.

## Threading
GUI thread owns all widgets. The worker threads are the capture threads (`ScreenGrabber`, `MultiGrabber`); they communicate via signals
and a lock-protected target rectangle.

## Dependencies
PySide6 (>=6.6,<7), `mss` (screen capture), pytest (dev only). Everything else is ctypes against user32.
