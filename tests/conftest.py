"""Shared Qt bootstrap: one QApplication for the whole session (widgets need it)."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

_app = QApplication.instance() or QApplication([])
