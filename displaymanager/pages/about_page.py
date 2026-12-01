"""About page."""
import platform

import PySide6
from PySide6.QtWidgets import QFrame, QLabel, QVBoxLayout, QWidget

from .. import __version__


_IS_WINDOWS = platform.system() == "Windows"
_BLACK_SCREEN_HINT = (
    "If a screen ever stays black, press <b>Win + P</b> and choose a display mode."
    if _IS_WINDOWS else
    "If a screen ever stays black, wait for the countdown: the previous settings come back by themselves.")
_UNDER_THE_HOOD = (
    "Windows DisplayConfig API (display modes, snapshot/restore) and ChangeDisplaySettingsEx "
    "(resolution, refresh rate, orientation, position, primary)."
    if _IS_WINDOWS else
    "xrandr on X11 (read-only on Wayland), with the system display information from /sys/class/drm.")


def system_line() -> str:
    system = platform.system() or "Unknown OS"
    if system == "Windows":
        return f"Windows {platform.version()}"
    return f"{system} {platform.release()}"


class AboutPage(QWidget):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        title = QLabel("About")
        title.setObjectName("h1")
        card = QFrame()
        card.setObjectName("card")
        body = QLabel(
            f"<h3>Display Manager {__version__}</h3>"
            "<p>A small control panel for the monitors connected to this PC. "
            "Every setting is applied to the real display configuration of this computer.</p>"
            "<p><b>Safety:</b> after each change you get a countdown. If you don't press "
            "<i>Keep changes</i> in time, your previous settings are restored automatically. "
            f"{_BLACK_SCREEN_HINT}</p>"
            f"<p><b>Under the hood:</b> {_UNDER_THE_HOOD}</p>"
            f"<p style='color:gray'>{system_line()} · Python {platform.python_version()} · "
            f"PySide6 {PySide6.__version__}</p>")
        body.setWordWrap(True)
        body.setOpenExternalLinks(False)
        lay = QVBoxLayout(card)
        lay.setContentsMargins(24, 20, 24, 20)
        lay.addWidget(body)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(28, 24, 28, 16)
        outer.setSpacing(14)
        outer.addWidget(title)
        outer.addWidget(card)
        outer.addStretch(1)
