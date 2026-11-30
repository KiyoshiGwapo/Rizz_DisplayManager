# CLAUDE.md — Display Manager

PySide6 control panel for the monitors on a Windows 10/11 PC. It changes the **real** Windows display
configuration (no simulation) and has a **Remote View** page to see and control an extended display
from inside the app.

## Run and test
- Run: `run.bat` (creates `.venv`, installs `requirements.txt`, starts the app). Manual: `.venv\Scripts\python main.py`.
- Tests: `.venv\Scripts\python -m pytest tests -q` from the project root. Use `python -m pytest`, not bare `pytest`.
- Read-only hardware dump: `python diagnose.py`.
- Display changes and mouse injection need real hardware; automated tests never touch real input.

## Where things live
Full tree in `docs/PROJECT_STRUCTURE.md`. Short version:
- `displaymanager/services/` — the only code that talks to Windows (`windows/` has ctypes bindings).
- `displaymanager/pages/`, `ui/` — Qt UI; talks only to services through `state.py`.
- `displaymanager/utils/` — pure helpers (geometry, remote_map).
- `tests/` — pytest, offscreen Qt (`tests/conftest.py` provides the shared QApplication).

## Docs
`docs/` holds PRD, ARCHITECTURE, DESIGN, DEVELOPMENT_GUIDE, PROJECT_STRUCTURE, RULES, SECURITY, TASK and MEMORY
(decision log). Specs and plans are in `docs/superpowers/`. Read `docs/RULES.md` before changing code.

## Working agreements
- No git repo here: there are no commits. Do not `git init` without asking.
- Never inject real mouse/keyboard input or register a real hotkey in tests; patch `winput` / `GlobalHotkey`.
- Any exit from Remote View control mode must never leave a mouse button stuck.
- Update `docs/TASK.md` and `docs/MEMORY.md` when a task finishes or a design decision changes.
