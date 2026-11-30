"""Locate bundled resources, both from source and from a PyInstaller build."""
import sys
from pathlib import Path


def resource_path(relative: str) -> Path:
    base = getattr(sys, "_MEIPASS", None)
    root = Path(base) / "displaymanager" if base else Path(__file__).resolve().parent.parent
    return root / relative
