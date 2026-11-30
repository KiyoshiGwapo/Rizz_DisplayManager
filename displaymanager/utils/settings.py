"""User preferences (theme, revert countdown), persisted with QSettings."""
import logging

from PySide6.QtCore import QSettings

log = logging.getLogger(__name__)


class AppSettings:
    def __init__(self) -> None:
        self._s = QSettings("DisplayManager", "DisplayManager")
        if self._s.status() != QSettings.Status.NoError:    # corrupt or unreadable store
            log.warning("Settings store problem (%s); using defaults where values are unreadable",
                        self._s.status())

    @property
    def theme(self) -> str:
        try:
            value = self._s.value("theme", "dark")
        except Exception:
            log.warning("Could not read the theme setting", exc_info=True)
            return "dark"
        return value if value in ("dark", "light") else "dark"

    @theme.setter
    def theme(self, value: str) -> None:
        self._write("theme", value)

    @property
    def countdown(self) -> int:
        try:
            return max(5, min(60, int(self._s.value("countdown", 15))))
        except (TypeError, ValueError):
            log.warning("Invalid countdown setting; using 15")
            return 15

    @countdown.setter
    def countdown(self, value: int) -> None:
        self._write("countdown", int(value))

    def _write(self, key: str, value) -> None:
        """Preferences are a convenience: a failed write is logged, never fatal."""
        try:
            self._s.setValue(key, value)
            self._s.sync()
            if self._s.status() != QSettings.Status.NoError:
                log.warning("Could not save setting %r (%s)", key, self._s.status())
        except Exception:
            log.warning("Could not save setting %r", key, exc_info=True)
