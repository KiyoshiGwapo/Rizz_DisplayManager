"""Left navigation bar."""
from PySide6.QtCore import QSize, Signal
from PySide6.QtWidgets import (QButtonGroup, QFrame, QHBoxLayout, QLabel, QPushButton,
                               QVBoxLayout)

from . import icons
from .theme import DARK, Theme

NAV_ITEMS = ["Overview", "Display Settings", "Display Arrangement", "Live Wall", "Remote View", "Connections", "About"]
NAV_ICONS = ["overview", "display-settings", "arrangement", "live-wall", "remote-view", "connections", "about"]


class Sidebar(QFrame):
    navigated = Signal(int)
    themeToggled = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("sidebar")
        self.setFixedWidth(232)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 22, 14, 16)
        lay.setSpacing(4)

        brand_row = QHBoxLayout()
        brand_row.setContentsMargins(8, 0, 0, 0)
        brand_row.setSpacing(10)
        self._brand_icon = QLabel()
        self._brand_icon.setObjectName("brandIcon")
        self._brand_icon.setFixedSize(24, 24)
        brand = QLabel("Display Manager")
        brand.setObjectName("brand")
        brand_row.addWidget(self._brand_icon)
        brand_row.addWidget(brand, 1)
        lay.addLayout(brand_row)
        lay.addSpacing(18)

        self._group = QButtonGroup(self)
        self._buttons = []
        for i, (text, ic) in enumerate(zip(NAV_ITEMS, NAV_ICONS)):
            btn = QPushButton(text)
            btn.setCheckable(True)
            icons.set_button_icon(btn, ic, nav=True)
            self._group.addButton(btn, i)
            self._buttons.append(btn)
            lay.addWidget(btn)
        self._group.idClicked.connect(self.navigated)
        self._buttons[0].setChecked(True)

        lay.addStretch(1)
        self.theme_btn = QPushButton("Light mode")
        self.theme_btn.setObjectName("themeToggle")
        self.theme_btn.clicked.connect(self.themeToggled)
        lay.addWidget(self.theme_btn)
        self.apply_theme(DARK)

    def apply_theme(self, theme: Theme) -> None:
        """Re-tint icons and label the toggle with the mode it switches to."""
        self._brand_icon.setPixmap(icons.pixmap("monitor", theme.accent, 24))
        to_dark = theme.name == "light"
        self.theme_btn.setText("Dark mode" if to_dark else "Light mode")
        self.theme_btn.setIcon(icons.icon(n := "moon" if to_dark else "sun", icons.color_for(n, theme.muted), 18))
        self.theme_btn.setIconSize(QSize(18, 18))
        for b in self._buttons:
            icons.tint(b, theme)

    def select(self, index: int) -> None:
        self._buttons[index].setChecked(True)
