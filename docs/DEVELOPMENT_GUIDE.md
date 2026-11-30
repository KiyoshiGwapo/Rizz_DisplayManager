# Development Guide

## Setup
Python 3.10+ on Windows 10/11.
```bat
run.bat                      :: creates .venv, installs requirements.txt, starts the app
setup.bat                    :: install only
.venv\Scripts\pip install -r requirements-dev.txt   :: pytest
```

## Daily commands
| Task | Command |
|---|---|
| Run the app | `run.bat` or `.venv\Scripts\python main.py` |
| All tests | `.venv\Scripts\python -m pytest tests -q` |
| One file | `.venv\Scripts\python -m pytest tests/test_control_mode.py -v` |
| What Windows reports | `python diagnose.py` (read-only) |
| Build exe | `build_exe.bat` |

## Adding a page
1. Create `displaymanager/pages/<name>_page.py` (follow `arrangement_page.py`: title, muted hint, content).
2. Add the label to `NAV_ITEMS` in `ui/sidebar.py`.
3. Add the page to the tuple in `ui/main_window.py` **in the same order** as `NAV_ITEMS`.

## Adding a Windows call
Bindings (structs, argtypes, restype) go in `services/windows/native.py`; thin wrappers in a module under
`services/windows/`; UI never imports `native` directly.

## Testing rules
- Pure logic gets pytest tests (`remote_map`, `normalize_abs`).
- Qt tests run offscreen; `tests/conftest.py` sets this and provides one shared `QApplication`.
- Patch `winput` and `GlobalHotkey` in tests. A test that moves the real mouse is a bug.
- Hardware behaviour is verified manually using the checklist in `README.md`.

## Style
`from __future__ import annotations`, short module docstrings, dataclasses for plain data, type hints on public functions,
no comments that restate the code.

## Workflow
Design in `docs/superpowers/specs/`, plan in `docs/superpowers/plans/`. There is no git repo; keep `docs/TASK.md` current.
