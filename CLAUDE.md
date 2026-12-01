# CLAUDE.md — Display Manager

PySide6 control panel for the monitors on a Windows 10/11 PC or a Linux desktop. It changes the **real**
display configuration (no simulation) and has a **Remote View** page to see and control an extended display
from inside the app. Linux: X11 is full; Wayland is read-only (screens are listed, nothing can be changed).

## Run and test
- Run (Windows): `run.bat` (creates `.venv`, installs `requirements.txt`, starts the app). Manual: `.venv\Scripts\python main.py`.
- Run (Linux): `./run.sh` (run `chmod +x run.sh` once if it is not executable).
- Tests: `.venv\Scripts\python -m pytest tests -q` from the project root. Use `python -m pytest`, not bare `pytest`.
- Read-only hardware dump: `python diagnose.py`.
- Display changes and mouse injection need real hardware; automated tests never touch real input.

## Where things live
Full tree in `docs/PROJECT_STRUCTURE.md`. Short version:
- `displaymanager/services/` — the only code that talks to the OS (`windows/` and `linux/` hold the platform backends).
- `displaymanager/pages/`, `ui/` — Qt UI; talks only to services through `state.py`.
- `displaymanager/utils/` — pure helpers (geometry, remote_map, connection_kind, connection_doctor).
- `displaymanager/pages/connections_page.py` — Connections: guided "Connect a TV" helper and screen list.
- `tests/` — pytest, offscreen Qt (`tests/conftest.py` provides the shared QApplication).

## Docs
`docs/` holds PRD, ARCHITECTURE, DESIGN, DEVELOPMENT_GUIDE, PROJECT_STRUCTURE, RULES, SECURITY, TASK and MEMORY
(decision log). Specs and plans are in `docs/superpowers/`. Read `docs/RULES.md` before changing code.

## Working agreements
- A git repo exists (branch `main`). Do not commit unless the user asks.
- Never inject real mouse/keyboard input or register a real hotkey in tests; patch `winput` / `GlobalHotkey`.
- Any exit from Remote View control mode must never leave a mouse button stuck.
- Update `docs/TASK.md` and `docs/MEMORY.md` when a task finishes or a design decision changes.
