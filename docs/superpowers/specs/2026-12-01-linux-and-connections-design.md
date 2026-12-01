# Linux support + Connections page — design (approved 2026-12-01)

## Intent
1. **Linux support.** The app runs on Linux as well as Windows 10/11. The user does not care about Linux
   specifics: best effort, never crash, be honest about what the desktop blocks.
2. **Connections page.** Built for the user's friend, who can't get his laptop's HDMI picture onto his TV.
   A guided "Connect a TV" helper that says in plain words what is wrong and offers one-click fixes, plus a
   list of every screen with how it is attached (HDMI, DisplayPort, USB adapter, wireless, built-in...).

## Goals / non-goals / anti-goals
- Goals: Windows keeps working exactly as today; Linux X11 gets the full app; Linux Wayland starts and
  shows monitors read-only; a non-technical person can get a TV working from the Connections page.
- Non-goals: macOS; Wayland layout changes via GNOME/KDE D-Bus APIs; implementing a Miracast sender;
  switching the audio device automatically; a background auto-fixer.
- Anti-goals: any display change that skips confirm + `SafeApplier` (snapshot, countdown, revert); a crash
  or traceback on Linux; a Linux bug that changes Windows behaviour; jargon on the Connections page.

## Approaches
- Connections: **A. guided helper (picked)** — live diagnosis + one-click fixes + checklist + screen list.
  B. list + buttons only — friend still has to figure out what's wrong. C. background auto-fixer — changes
  screens without consent, breaks rule 2. User picked A.
- Linux: **backend split under one `DisplayService` interface (picked)**, X11 via the `xrandr` CLI and
  python-xlib, Wayland read-only via `/sys/class/drm`. Alternatives dropped: per-desktop D-Bus APIs
  (GNOME Mutter / KDE kscreen — large, per-DE, user doesn't care); refusing to start on Wayland (crash-like).

## Design — platform layer
- `services/display_service.py` becomes the platform-neutral base: `DisplayService` (abstract) with
  `detect()`, `supported_modes(mon)`, `snapshot()`, `restore(snap)`, `set_extend()`, `set_duplicate()`,
  `apply_layout(layout)`, `redetect()`, plus a `capabilities` property. `show_only()` and the
  validation at the top of `apply_layout` (one display on, primary enabled, all still connected) move to
  the base because they are platform-neutral. `Snapshot` stays here (its `config` is backend-opaque).
  `create_display_service()` picks the backend from `sys.platform`.
- `Capabilities` dataclass (in `models/display.py`): `can_apply`, `can_capture`, `can_control`, and
  `reason: str` (plain sentence shown when something is greyed out). Windows: all True.
- Windows backend: current code moves unchanged to `services/windows/backend.py`
  (`WindowsDisplayService`). New `redetect()`: `SetDisplayConfig(0, NULL, 0, NULL,
  SDC_APPLY | SDC_USE_DATABASE_CURRENT | SDC_FORCE_MODE_ENUMERATION)`; failures are logged and ignored.
- Linux backend `services/linux/`:
  - `xrandr.py` — pure parser of `xrandr --query` text into outputs (name, connected, active, primary,
    geometry, rotation, current/preferred mode, mode list) and a pure command builder from a `Layout`
    (`--output X --mode WxH --rate R --pos XxY --rotate normal|left|inverted|right [--primary]` or
    `--off`). One `xrandr` call applies the whole layout. `subprocess.run` with list args, timeout 10 s,
    non-zero exit -> `DisplayError` with stderr.
  - `sysfs.py` — read-only Wayland fallback: each `/sys/class/drm/card*-<connector>/` with `status`
    `connected`, model name from the `edid` file (descriptor 0xFC) when readable, modes from `modes`.
    Active/geometry unknown -> report connected monitors as active with their first mode, x=y=0 except
    side by side; good enough for display only.
  - `backend.py` — `LinuxDisplayService`. Session = `wayland` if `XDG_SESSION_TYPE == "wayland"` or
    (`WAYLAND_DISPLAY` set and no `DISPLAY`); else X11 when `xrandr` is on PATH and `DISPLAY` is set; else
    "headless" (sysfs, read-only). X11: everything works; snapshot = detected `Layout`, restore =
    `apply_layout`; extend = `--auto` outputs placed left-to-right by number; duplicate = largest mode
    common to all connected outputs, all at 0,0 (fall back to `--same-as` primary with `--auto`);
    redetect = `xrandr --query` (probes outputs). Wayland/headless: `can_apply=False`, operations raise
    `DisplayError(reason)`; reason text: "Your Linux desktop (Wayland) doesn't let apps change screens.
    Use your system's Display settings, or log in with an X11 session."
  - `device_name` on Linux = xrandr output name (`HDMI-1`) or sysfs connector (`HDMI-A-1`); `Monitor.number`
    keeps working (trailing digits). `connection` is derived from the name (see Connections).
- Input / hotkey facades so the UI never imports a platform module:
  - `services/input_service.py`: `get_cursor_pos`, `set_cursor_pos`, `clip_cursor`, `unclip_cursor`
    dispatching to `services/windows/input.py` or `services/linux/input.py`.
  - `services/hotkey.py`: exports `GlobalHotkey` from `services/windows/hotkey.py` or
    `services/linux/hotkey.py` (same API: `triggered`, `register() -> bool`, `unregister()`).
  - Linux input (python-xlib, X11 only): query/warp pointer; there is no global clip, so `clip_cursor`
    stores the rect and warps the pointer back inside if it is outside; the existing control timer already
    calls `clip_cursor` every tick, which makes this a soft clip. `unclip_cursor` clears it, never raises.
  - Linux hotkey: `XGrabKey` on the root window for Space (with NumLock/CapsLock mask variants), events read
    on a `QSocketNotifier` on the X connection fd; `register()` returns False on any X error (BadAccess) so
    control does not start, exactly like Windows.
  - `remote_view_widget.py` imports `from ...services import input_service as winput` and
    `from ...services.hotkey import GlobalHotkey` (names kept so existing test patches still work).
  - Remote View / Live Wall disable themselves with `capabilities.reason` when `can_capture` /
    `can_control` is False (Wayland: mss can't grab).
- `app.py`: drop the Windows-only exit; build the service with `create_display_service()`. Platform
  modules are imported lazily so importing on the other OS never fails (`ctypes.WinDLL` only on win32).
- Packaging: `requirements.txt` adds `python-xlib>=0.33; sys_platform == "linux"`. New `run.sh` (venv,
  install, run). `diagnose.py` prints a note and the Linux backend's detect() on Linux.
- Docs: `RULES.md` rule 1 becomes "Windows 10/11 and Linux; OS calls live in `services/`"; `CLAUDE.md`
  notes the git repo now exists and Linux support.

## Design — Connections page
- `utils/connection_kind.py` (pure): `kind_of(connection: str, device_name: str) -> ConnKind` with
  `ConnKind` enum + `label` + `icon`: HDMI, DISPLAYPORT, USB_ADAPTER ("Wired (indirect)", DisplayLink /
  `DVI-I-*-*` style names), WIRELESS ("Miracast"), BUILT_IN ("Internal", LVDS, embedded DP, `eDP`,
  `LVDS`, `DSI`), VGA, DVI, VIRTUAL, OTHER. Windows uses `Monitor.connection`; Linux the output name.
  USB-C carrying DisplayPort shows as DisplayPort (OS can't tell) — label "DisplayPort / USB-C".
- `utils/connection_doctor.py` (pure, no Qt/OS): `diagnose(monitors, caps, tv_no_signal: bool) -> Diagnosis`
  with `state` (NO_EXTERNAL, EXTERNAL_OFF, NO_SIGNAL, WORKING, READ_ONLY), `title`, `detail`, `target`
  (device of the external screen), `fixes: list[str]` from {"duplicate", "extend", "only", "safe",
  "redetect", "cast", "sound"}, `checklist: list[str]`. "External" = connected and kind not BUILT_IN.
  Rules, first match wins:
  1. No external connected -> NO_EXTERNAL: "No TV found yet." Fixes: redetect, cast. Checklist: cable
     pushed in at both ends; TV is on; TV input set to the HDMI port you used (HDMI 1/2/3, via the TV
     remote's Input/Source button); try another HDMI port or cable; some laptops need Fn+F-key for display.
  2. External connected but not active -> EXTERNAL_OFF: "Your TV is plugged in, but the laptop isn't
     sending it a picture." Fixes: duplicate, extend, only.
  3. `tv_no_signal` and external active -> NO_SIGNAL: "The laptop is sending a picture the TV may not
     accept." Fixes: safe, redetect. Checklist: TV input source; try another port.
  4. External active -> WORKING: "Your TV is working." Fixes: sound (+ duplicate/extend to switch modes).
     Tip: "No sound on the TV? Pick the TV in Sound settings."
  If `caps.can_apply` is False, display fixes are dropped and state becomes READ_ONLY with `caps.reason`
  appended to detail (checklist still shown).
- `safe_mode(modes) -> VideoMode | None` (pure, same module): 1920x1080@60 if listed, else the largest
  mode <= 1920x1080 at 60 Hz, else the largest mode at 60 Hz, else None (then "safe" isn't offered).
- Service additions: `DisplayService.set_safe_mode(device)` in the base (builds a `Layout` from detect()
  with that display's mode replaced by `safe_mode(...)`, then `apply_layout`). `services/system_links.py`:
  `open_cast_settings()` and `open_sound_settings()` -> bool. Windows: `os.startfile` of
  `ms-settings-connectabledevices:devicediscovery` for cast (fallback `ms-settings:display`) and
  `ms-settings:sound`. Linux: `gnome-network-displays` if on PATH for cast else False; sound via the first
  of `gnome-control-center sound`, `systemsettings kcm_pulseaudio`, `pavucontrol` on PATH. False -> the
  page shows "Open your system's Sound/Cast settings" text instead.
- `pages/connections_page.py`: `ConnectionsPage(state)`, signal `modeRequested(str kind, str device)`
  (same as Overview; kind adds "safe").
  - Header "Connections" + muted subtitle "Plug in a TV or screen and follow the steps."
  - **Helper card** (top): big status title + detail; a row of fix buttons (labels: "Show same picture
    on TV" = duplicate, "Use TV as second screen" = extend, "TV only" = only, "Fix 'No signal'" = safe,
    "Look for screens again" = redetect, "Cast wirelessly" = cast, "Sound settings" = sound); a checkbox
    -style button "My TV says No signal" that sets `tv_no_signal` and re-diagnoses; checklist as a
    numbered list. When a new external screen appears (device not seen at the last diagnosis) the status
    line shows "New screen found: <kind label>" for that refresh.
  - **Screens list**: one row per known monitor: kind icon + "Display N - Name", kind label, status
    ("On" / "Plugged in, picture off" / "Unplugged"), resolution when on.
  - Rebuilds on `state.monitorsChanged` (state already polls every 2.5 s). redetect calls
    `service.redetect()` then `state.refresh(reset_pending=True)`; errors -> `state.message`.
- `ui/main_window.py`: page added; `modeRequested` -> `request_mode`; `request_mode` gains kind "safe"
  ("set Display N to a picture size most TVs accept (WxH at 60 Hz)") through the same confirm +
  `SafeApplier`. Sidebar: "Connections" with new `connections` icon (plug) inserted **before About** so
  existing indices stay: Overview 0, Settings 1, Arrangement 2, Live Wall 3, Remote View 4,
  Connections 5, About 6.

## Testing
- Pure tests: xrandr parser on captured sample outputs (laptop + HDMI TV off, extended, mirrored, rotated,
  disconnected), command builder, sysfs reader on `tmp_path` fixtures, session detection via env
  monkeypatch, `kind_of` table, every `diagnose` rule incl. READ_ONLY, `safe_mode` cases.
- Service tests: `LinuxDisplayService` with `subprocess.run` patched; `create_display_service` picks the
  backend by patched `sys.platform`; base `show_only` / `set_safe_mode` with a fake backend.
- UI tests (offscreen): Connections page shows the right buttons per state, buttons emit
  `modeRequested`, redetect calls the service, rows rebuild on `monitorsChanged`; main window routes
  "safe". Existing 106 tests keep passing. No real input, hotkey, subprocess or display change in tests.
- Manual: HDMI TV on Windows (each state + fixes); Linux X11 detect/apply/Remote View; Wayland starts
  read-only.

## Calls settled after the builder check (designer's calls)
1. Windows `Monitor.connection` strings come from `_OUTPUT_TECH` in `services/windows/displayconfig.py`
   ("HDMI", "DisplayPort", "DisplayPort (embedded)", "Internal", "LVDS", "Miracast", "Wired (indirect)",
   "Virtual (indirect)", "DVI", "VGA", ...). `kind_of` maps exactly those plus Linux output names.
   **External** = kind in {HDMI, DISPLAYPORT, USB_ADAPTER, WIRELESS, VGA, DVI, OTHER-with-non-empty
   text}. BUILT_IN, VIRTUAL and empty/unknown-with-empty-text never count as external.
2. `target` when several externals: the one that appeared most recently (newest in the page's seen set),
   else HDMI first, else lowest display number. Duplicate / extend act on all screens (topology);
   "TV only" and "Fix 'No signal'" act on `target` only. Labels say "TV" generically.
3. Windows `detect()` already reports plugged-in-but-off screens as `connected=True, active=False`
   (`has_monitor` path); "Unplugged" rows come from `AppState._known`. No service change needed.
4. `tv_no_signal` is sticky until the user un-toggles it, the target changes/unplugs, or a "safe" change
   is kept. "New screen found" baseline = externals present when the page was created; nothing is "new"
   on first launch.
5. If `safe_mode` is None, NO_SIGNAL still offers duplicate, extend and redetect plus the checklist.
6. `services/display_service.py` keeps exporting `DisplayService` (now the base) and `Snapshot`;
   `services/windows/backend.py` holds `WindowsDisplayService`. Existing tests keep their imports.
7. Wayland/headless: every display operation raises `DisplayError(caps.reason)`, same text everywhere.
8. Linux input/hotkey import `Xlib` lazily inside functions/`register()`; tests inject a fake `Xlib` via
   `sys.modules` monkeypatch for logic tests; nothing touches a real X server.
9. No git commits unless the user asks.

## Left to the builder
Exact styling (reuse theme tokens / existing object names), icon drawings, xrandr parsing details for
odd outputs, Linux hotkey edge cases, wording polish within the plain-language rule.
