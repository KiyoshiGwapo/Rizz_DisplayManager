"""Dark / light colour palettes and the stylesheet builder."""
from dataclasses import dataclass, fields

from ..utils.paths import resource_path


@dataclass(frozen=True)
class Theme:
    name: str
    bg: str
    surface: str
    surface2: str
    border: str
    text: str
    muted: str
    accent: str
    accent_text: str
    danger: str
    success: str
    warning: str
    accent_soft: str
    hover: str
    pressed: str
    surface3: str


DARK = Theme("dark", "#111317", "#1a1d23", "#242831", "#2d323d", "#e8eaee", "#98a0ad",
             "#4c8dff", "#ffffff", "#e5534b", "#3fb27f", "#d9a441",
             "#1f2f4d", "#2c313c", "#222731", "#171a1f")
LIGHT = Theme("light", "#f3f5f8", "#ffffff", "#edf0f6", "#d6dce6", "#1b1f27", "#5d6675",
              "#2563eb", "#ffffff", "#d03a32", "#1f9d68", "#b7791f",
              "#e3ecfd", "#e6ebf4", "#dde3ee", "#f8f9fc")

THEMES = {"dark": DARK, "light": LIGHT}


def build_stylesheet(theme: Theme) -> str:
    qss = resource_path("assets/styles/base.qss").read_text(encoding="utf-8")
    for f in fields(theme):
        qss = qss.replace(f"@{f.name}@", str(getattr(theme, f.name)))
    return qss
