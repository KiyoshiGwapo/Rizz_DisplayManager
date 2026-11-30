"""Application bootstrap."""
import logging
import sys

log = logging.getLogger("displaymanager.app")


def main() -> int:
    from .utils.logging_setup import install_excepthooks, setup_logging

    log_path = setup_logging()
    install_excepthooks()
    log.info("Starting Display Manager (log: %s)", log_path)

    if sys.platform != "win32":
        print("Display Manager only runs on Windows 10/11.")
        return 1

    try:
        from PySide6.QtWidgets import QApplication, QMessageBox

        from .services.display_service import DisplayService
        from .state import AppState
        from .ui.main_window import MainWindow
        from .utils.settings import AppSettings

        app = QApplication(sys.argv)
        app.setApplicationName("Display Manager")
        app.setOrganizationName("DisplayManager")
    except Exception:
        log.exception("Could not initialise Qt")
        return 2

    try:
        state = AppState(DisplayService(), AppSettings())
        window = MainWindow(state)
        window.show()
    except Exception as exc:
        log.exception("Startup failed")
        QMessageBox.critical(None, "Display Manager could not start",
                             f"{type(exc).__name__}: {exc}\n\nSee the log file for details:\n{log_path}")
        return 3
    code = app.exec()
    log.info("Exited with code %s", code)
    return code
