"""Logging and last-resort exception hooks.

`setup_logging` writes a rotating log file plus the console. `install_excepthooks` makes an
unhandled exception (main thread, worker thread, or a Qt slot) get logged and shown once in a dialog
instead of killing the app. Pure stdlib; Qt is imported lazily so this module is testable.
"""
from __future__ import annotations

import logging
import os
import sys
import threading
import time
import traceback
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Callable

LOG = logging.getLogger("displaymanager")
_FORMAT = "%(asctime)s %(levelname)s %(name)s [%(threadName)s] %(message)s"
_DIALOG_COOLDOWN = 5.0        # seconds; a repeating timer bug must not spawn endless dialogs
_last_dialog = 0.0


def log_dir() -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home())
    return Path(base) / "DisplayManager" / "logs"


def setup_logging(directory: Path | None = None, level: int = logging.INFO) -> Path | None:
    """Configure the root 'displaymanager' logger. Returns the log file path, or None if only
    the console could be used (read-only disk, bad permissions). Never raises."""
    LOG.setLevel(level)
    for h in list(LOG.handlers):
        LOG.removeHandler(h)
        try:
            h.close()
        except Exception:
            pass
    fmt = logging.Formatter(_FORMAT)
    console = logging.StreamHandler()
    console.setFormatter(fmt)
    LOG.addHandler(console)
    LOG.propagate = False
    path: Path | None = None
    try:
        d = directory or log_dir()
        d.mkdir(parents=True, exist_ok=True)
        path = d / "displaymanager.log"
        fh = RotatingFileHandler(path, maxBytes=512_000, backupCount=3, encoding="utf-8")
        fh.setFormatter(fmt)
        LOG.addHandler(fh)
    except OSError as exc:
        path = None
        LOG.warning("File logging unavailable (%s); logging to console only.", exc)
    return path


def _default_show(title: str, text: str) -> None:
    from PySide6.QtCore import QThread
    from PySide6.QtWidgets import QApplication, QMessageBox
    app = QApplication.instance()
    if app is None or QThread.currentThread() is not app.thread():
        return                       # a dialog from a worker thread is unsafe; the log has it
    QMessageBox.critical(None, title, text)


def report_exception(exc_type, exc, tb, where: str = "",
                     show: Callable[[str, str], None] | None = None) -> None:
    """Log an unhandled exception and show a (rate limited) dialog. Never raises."""
    global _last_dialog
    try:
        LOG.error("Unhandled exception%s", f" in {where}" if where else "",
                  exc_info=(exc_type, exc, tb))
        now = time.monotonic()
        if now - _last_dialog < _DIALOG_COOLDOWN:
            return
        _last_dialog = now
        (show or _default_show)(
            "Unexpected error",
            f"{getattr(exc_type, '__name__', 'Error')}: {exc}\n\nDetails were saved to the log:\n{log_dir()}")
    except Exception:
        try:
            traceback.print_exception(exc_type, exc, tb)
        except Exception:
            pass


def install_excepthooks(show: Callable[[str, str], None] | None = None) -> None:
    def hook(exc_type, exc, tb) -> None:
        if issubclass(exc_type, KeyboardInterrupt):
            sys.__excepthook__(exc_type, exc, tb)
            return
        report_exception(exc_type, exc, tb, show=show)

    def thread_hook(args) -> None:
        if args.exc_type is SystemExit:
            return
        name = args.thread.name if args.thread else "?"
        report_exception(args.exc_type, args.exc_value, args.exc_traceback, f"thread {name}", show=show)

    sys.excepthook = hook
    threading.excepthook = thread_hook
