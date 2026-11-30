from displaymanager.ui import icons
from displaymanager.ui.sidebar import Sidebar
from displaymanager.ui.theme import DARK, LIGHT, build_stylesheet


def test_every_icon_renders():
    for name in icons.ICONS:
        ic = icons.icon(name, "#ff0000", 20)
        assert not ic.isNull(), name
        pm = ic.pixmap(20, 20)
        assert not pm.isNull() and not pm.toImage().isNull(), name


def test_stylesheet_has_no_unresolved_tokens():
    for t in (DARK, LIGHT):
        assert "@" not in build_stylesheet(t)


def test_sidebar_theme_toggle_label():
    sb = Sidebar()
    sb.apply_theme(LIGHT)
    assert sb.theme_btn.text() == "Dark mode"
    sb.apply_theme(DARK)
    assert sb.theme_btn.text() == "Light mode"
    assert not sb._buttons[0].icon().isNull()
