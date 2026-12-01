"""Small Lucide-style stroke icon set, drawn from inline SVG and recoloured per theme."""
from __future__ import annotations

from PySide6.QtCore import QByteArray, QRectF, QSize, Qt
from PySide6.QtGui import QGuiApplication, QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QApplication, QPushButton

from .theme import DARK, Theme

_ICON_PROP = "dmIcon"
_ROLE_PROP = "dmIconRole"
_current: Theme = DARK

_R = '<rect x="{}" y="{}" width="{}" height="{}" rx="{}"/>'

ICONS: dict[str, str] = {
    "overview": _R.format(3, 3, 7, 9, 1) + _R.format(14, 3, 7, 5, 1) + _R.format(14, 12, 7, 9, 1)
                + _R.format(3, 16, 7, 5, 1),
    "display-settings": '<path d="M21 4h-7M10 4H3M21 12h-9M8 12H3M21 20h-5M12 20H3M14 2v4M8 10v4M16 18v4"/>',
    "arrangement": _R.format(3, 3, 7, 7, 1) + _R.format(14, 3, 7, 7, 1) + _R.format(14, 14, 7, 7, 1)
                   + _R.format(3, 14, 7, 7, 1),
    "live-wall": _R.format(2, 3, 9, 7, 1) + _R.format(13, 3, 9, 7, 1)
                 + _R.format(2, 14, 9, 7, 1) + _R.format(13, 14, 9, 7, 1),
    "remote-view": _R.format(2, 3, 20, 14, 2) + '<path d="M12 17v4M8 21h8"/>'
                   '<path d="M10 7.75a.75.75 0 0 1 1.142-.638l3.664 2.249a.75.75 0 0 1 0 1.278l-3.664 '
                   '2.25a.75.75 0 0 1-1.142-.638z"/>',
    "monitor": _R.format(2, 3, 20, 14, 2) + '<path d="M8 21h8M12 17v4"/>',
    "about": '<circle cx="12" cy="12" r="10"/><path d="M12 16v-4M12 8h.01"/>',
    "sun": '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41'
           'M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41"/>',
    "moon": '<path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z"/>',
    "apply": '<path d="M20 6 9 17l-5-5"/>',
    "cancel": '<path d="M18 6 6 18M6 6l12 12"/>',
    "identify": '<path d="M2.062 12.348a1 1 0 0 1 0-.696 10.75 10.75 0 0 1 19.876 0 1 1 0 0 1 0 .696 '
                '10.75 10.75 0 0 1-19.876 0"/><circle cx="12" cy="12" r="3"/>',
    "warning": '<path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z"/>'
               '<path d="M12 9v4M12 17h.01"/>',
    "refresh": '<path d="M3 12a9 9 0 0 1 9-9 9.75 9.75 0 0 1 6.74 2.74L21 8M21 3v5h-5'
               'M21 12a9 9 0 0 1-9 9 9.75 9.75 0 0 1-6.74-2.74L3 16M8 16H3v5"/>',
    "reset": '<path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8M3 3v5h5"/>',
    "star": '<path d="M12 2l3.09 6.26L22 9.27l-5 4.87 1.18 6.88L12 17.77l-6.18 3.25L7 14.14 2 9.27l6.91-1.01z"/>',
    "pointer": '<path d="M12.586 12.586 19 19"/><path d="M3.688 3.037a.497.497 0 0 0-.651.651l6.5 15.999a.501.501 '
               '0 0 0 .947-.062l1.569-6.083a2 2 0 0 1 1.448-1.479l6.124-1.579a.5.5 0 0 0 .063-.947z"/>',
    "extend": _R.format(3, 3, 18, 18, 2) + '<path d="M12 3v18"/>',
    "duplicate": _R.format(8, 8, 14, 14, 2)
                 + '<path d="M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2"/>',
    "configure": '<path d="M21 4h-7M10 4H3M21 12h-9M8 12H3M21 20h-5M12 20H3M14 2v4M8 10v4M16 18v4"/>',
    "connections": '<path d="M12 22v-5M9 8V2M15 8V2M18 8v5a4 4 0 0 1-4 4h-4a4 4 0 0 1-4-4V8Z"/>',
    "hdmi": '<path d="M3 7h18v6l-3 4H6l-3-4Z"/><path d="M8 11h8"/>',
    "usb": '<circle cx="10" cy="7" r="1"/><circle cx="4" cy="20" r="1"/><circle cx="20" cy="14" r="1"/>'
           '<path d="M10 8v6.5M4 19l6-4.5M10 14.5l10-.5M10 3v1"/>',
    "wireless": '<path d="M5 12.55a11 11 0 0 1 14.08 0M1.42 9a16 16 0 0 1 21.16 0M8.53 16.11a6 6 0 0 1 6.95 0M12 20h.01"/>',
    "laptop": _R.format(4, 4, 16, 12, 2) + '<path d="M2 20h20"/>',
}


# Per-icon accent colours; mid-tone so they read on both the dark and light themes.
ICON_COLORS: dict[str, str] = {
    "overview": "#4F8DF7", "display-settings": "#A78BFA", "arrangement": "#2DD4BF",
    "remote-view": "#F472B6", "live-wall": "#22D3EE", "monitor": "#38BDF8", "about": "#60A5FA", "sun": "#FBBF24",
    "moon": "#A5B4FC", "apply": "#22C55E", "cancel": "#EF4444", "identify": "#06B6D4",
    "warning": "#F59E0B", "refresh": "#3B82F6", "reset": "#F97316", "star": "#FACC15",
    "pointer": "#EC4899", "extend": "#8B5CF6", "duplicate": "#14B8A6", "configure": "#A78BFA",
    "connections": "#34D399", "hdmi": "#F59E0B", "usb": "#818CF8", "wireless": "#38BDF8", "laptop": "#94A3B8",
}


def color_for(name: str, fallback: str) -> str:
    return ICON_COLORS.get(name, fallback)


def _svg(name: str, color: str) -> bytes:
    body = ICONS[name]
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
            f'stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
            f'{body}</svg>').encode("utf-8")


def pixmap(name: str, color: str, size: int) -> QPixmap:
    screen = QGuiApplication.primaryScreen()
    dpr = max(1.0, screen.devicePixelRatio()) if screen else 1.0
    px = int(round(size * dpr))
    pm = QPixmap(px, px)
    pm.fill(Qt.GlobalColor.transparent)
    renderer = QSvgRenderer(QByteArray(_svg(name, color)))
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    renderer.render(p, QRectF(0, 0, px, px))
    p.end()
    pm.setDevicePixelRatio(dpr)
    return pm


def icon(name: str, color: str, size: int = 20, checked_color: str | None = None,
         disabled_color: str | None = None) -> QIcon:
    """Render a named icon in `color`. Optional colours for the checked / disabled states."""
    ic = QIcon()
    ic.addPixmap(pixmap(name, color, size), QIcon.Mode.Normal, QIcon.State.Off)
    ic.addPixmap(pixmap(name, checked_color or color, size), QIcon.Mode.Normal, QIcon.State.On)
    if disabled_color:
        ic.addPixmap(pixmap(name, disabled_color, size), QIcon.Mode.Disabled, QIcon.State.Off)
        ic.addPixmap(pixmap(name, disabled_color, size), QIcon.Mode.Disabled, QIcon.State.On)
    return ic


# --------------------------------------------------------------- theme-aware buttons
def tint(btn: QPushButton, theme: Theme) -> None:
    name = btn.property(_ICON_PROP)
    if not name:
        return
    if btn.property(_ROLE_PROP) == "nav":
        ic = icon(name, color_for(name, theme.muted), 20)
    elif btn.objectName() in ("primary", "danger"):
        ic = icon(name, theme.accent_text, 18, disabled_color=theme.muted)
    else:
        ic = icon(name, color_for(name, theme.text), 18, checked_color=theme.accent,
                  disabled_color=theme.muted)
    btn.setIcon(ic)
    d = 20 if btn.property(_ROLE_PROP) == "nav" else 18
    btn.setIconSize(QSize(d, d))


def set_button_icon(btn: QPushButton, name: str, nav: bool = False) -> None:
    """Attach an icon that is recoloured whenever the theme changes."""
    btn.setProperty(_ICON_PROP, name)
    if nav:
        btn.setProperty(_ROLE_PROP, "nav")
    tint(btn, _current)


def apply_theme(theme: Theme) -> None:
    """Re-tint every icon button in the application."""
    global _current
    _current = theme
    app = QApplication.instance()
    if app is None:
        return
    for w in app.allWidgets():
        if isinstance(w, QPushButton):
            tint(w, theme)
