# Product Requirements — Display Manager

## Purpose
A small, safe control panel for the monitors on a Windows 10/11 PC, plus a way to operate an extended
display without moving the physical mouse over to it.

## Users
A single power user with two or more monitors who changes layouts often and sometimes works away
from the extended display (distance, presenting, a TV or touch screen).

## Features

| Area | Requirement |
|---|---|
| Overview | A card per monitor: number, model, resolution, primary, active / inactive / disconnected. Mode buttons: Extend, Duplicate, Show only on Display N. |
| Display Settings | Resolution, refresh rate, orientation, set primary, identify. Only modes the hardware reports. |
| Display Arrangement | Drag monitors; edges snap so displays stay adjacent. |
| Safety | Confirmation before changes, countdown dialog (5-60 s, default 15), auto-revert, Revert button. |
| Remote View | Live picture of one active monitor inside the app. Take control (button, or click on the picture) moves the real cursor onto that monitor and locks it there; the physical mouse and keyboard then work natively on it. Space releases control. |

## Remote View requirements
- Pick any active monitor; picture updates about 24 times a second and stops when the page is hidden.
- Take control: the real cursor moves to the target (centre of the monitor via the button, or the matching point
  when clicking the picture) and is confined to that monitor until control ends. The picture draws the cursor.
- Mouse on the picture maps exactly to the real monitor, including monitors left of / above the primary,
  rotated monitors and mixed DPI.
- Typing works because the real keyboard focus is on the target display. Space cannot be typed while controlling.
- If Space cannot be reserved as the release key, control does not start and the page says why.
- Always a way out: Space releases control (the cursor returns to where it was), and leaving the page, changing
  or unplugging the monitor also ends it. No mouse button is left held after any exit.

## Non-goals
- Not a network remote desktop; local displays only.
- No audio, clipboard sync or file transfer.
- No control of elevated (admin) windows unless Display Manager itself runs as admin.
- No injected input (no `SendInput`) and no touch/pen injection. Capture mode with the real mouse was chosen
  over injection because injection was unreliable (see `docs/MEMORY.md`).

## Success criteria
- Display changes always have a safe way back.
- Remote View hover, click, drag, scroll and typing on the target behave as they do with the physical mouse.
- The cursor cannot leave the target monitor while controlling, and Space or an automatic exit always releases it.
- No stuck buttons, no crashes when a monitor is unplugged or the PC is locked mid-control.

## Source documents
- `docs/superpowers/specs/2026-11-19-remote-view-design.md` (original design; its control part is superseded).
- `docs/superpowers/specs/2026-11-19-remote-view-capture-mode-design.md` (current control design).
- `docs/superpowers/plans/2026-11-19-remote-view.md` and `docs/superpowers/plans/2026-11-19-remote-view-capture-mode.md` (plans).
