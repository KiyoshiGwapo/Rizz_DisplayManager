"""Snapshot -> change -> confirm-or-revert. Every display change goes through here."""
from __future__ import annotations

import logging
from typing import Callable

from PySide6.QtWidgets import QMessageBox, QWidget

from ..services.errors import DisplayError
from ..state import AppState
from .confirm_dialog import KeepChangesDialog

log = logging.getLogger(__name__)


class SafeApplier:
    def __init__(self, state: AppState, parent: QWidget) -> None:
        self.state = state
        self.parent = parent

    def run(self, action: Callable[[], None]) -> bool:
        """Run `action`, ask the user to confirm, revert if they don't. True if kept."""
        state, service = self.state, self.state.service
        caps = service.capabilities
        if not caps.can_apply:
            self._error("Can't change displays", caps.reason)
            return False
        state.busy = True
        try:
            try:
                snapshot = service.snapshot()
            except Exception as exc:
                log.exception("Snapshot before change failed")
                self._error("Can't change displays", _message(exc))
                return False

            try:
                action()
            except Exception as exc:
                log.exception("Applying the display change failed")
                self._error("The change could not be applied", _message(exc))
                self._restore(snapshot)
                return False

            state.refresh(reset_pending=True)
            kept = KeepChangesDialog(state.settings.countdown, self.parent).exec() == KeepChangesDialog.DialogCode.Accepted
            if not kept:
                self._restore(snapshot)
                state.message.emit("Previous display settings restored.")
            else:
                state.message.emit("Display changes applied.")
            return kept
        finally:
            state.busy = False
            state.refresh(reset_pending=True)

    def _restore(self, snapshot) -> None:
        try:
            self.state.service.restore(snapshot)
        except Exception as exc:
            log.exception("Restoring the previous display settings failed")
            self._error("Could not restore previous settings", _message(exc))

    def _error(self, title: str, text: str) -> None:
        QMessageBox.warning(self.parent, title, text)


def _message(exc: Exception) -> str:
    return str(exc) if isinstance(exc, DisplayError) else f"Unexpected error: {exc}"
