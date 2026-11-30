# Live Wall — design (approved 2026-11-26)

## Intent
A new sidebar page, **Live Wall**, that shows every active monitor as a tile with its live picture.
Clicking a tile opens **Remote View** with that monitor already selected, ready to watch / take control.

## Goals / non-goals
- Goals: see all screens at once, live (~5 fps); one click to jump into Remote View for a monitor.
- Non-goals: control from the wall itself, recording, per-tile settings.
- Anti-goals: noticeable CPU load; capturing while the page is hidden; any real input injection.

## Approaches
1. **One multi-monitor grabber thread at ~5 fps, small thumbnails (picked).** One `mss` instance grabs
   every active monitor rect per tick, scales to <= 640 px, emits `(device, QImage)`. Cheap, simple.
2. One `ScreenGrabber` per monitor at 24 fps — N threads, heavy, wasteful for thumbnails.
3. Grab the whole virtual desktop once and crop — one grab, but a huge image at 4K multi-monitor; dropped.

## Design
- `services/capture_service.py`: `MultiGrabber(QObject)` — `set_targets({device: (x,y,w,h)})`,
  `start()`, `stop()`, `running`; signals `frame(str, QImage)`, `failed(str)`. Same worker/zombie/
  queued-connection pattern as `ScreenGrabber`. `WALL_FPS = 5`, `THUMB_MAX_SIDE = 640`. A monitor whose
  grab fails is skipped that tick; worker gives up (emits `failed`) only after `MAX_FAILURES`
  consecutive ticks where every grab failed.
- `pages/live_wall_page.py`: `LiveWallPage(state)` — title, hint, a grid (2 columns; 1 if one monitor)
  of `_Tile` widgets. Tile = clickable frame with a scaled live image (keeps aspect, dark placeholder
  until the first frame), label "Display N - Name", sub-label "WxH" (+ " · Primary"). Tile click emits
  `monitorOpened(str device)`. Rebuilds tiles on `state.monitorsChanged`; starts the grabber in
  `showEvent`, stops in `hideEvent`. Shows `failed` text in a muted label.
- `pages/remote_view_page.py`: `show_device(device)` — selects that monitor in the picker (no-op if
  not active).
- `ui/sidebar.py` / `ui/icons.py`: nav item "Live Wall" with a new `live-wall` icon (2x2 screens grid),
  placed before Remote View. Indices: Overview 0, Settings 1, Arrangement 2, Live Wall 3, Remote View 4,
  About 5.
- `ui/main_window.py`: add the page; `monitorOpened` -> `remote_view.show_device(d)`,
  `sidebar.select(4)`, `stack.setCurrentIndex(4)`.
- Tests (offscreen, `mss`/grabber patched, no real input): MultiGrabber target handling + stop safety;
  page builds one tile per active monitor, click emits device, rebuild on monitorsChanged, grabber
  started/stopped on show/hide; `show_device` selects the picker entry.

## Left to the builder
Exact tile styling (reuse existing theme tokens / `card`-style object names), grid spacing.
