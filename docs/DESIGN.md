# Design

## Visual language
- Dark and light themes from tokens in `ui/theme.py` and the template `assets/styles/base.qss`
  (toggle in the sidebar). Colours come from the theme; widgets never hard-code colours except fallbacks.
- Modern styling: 12 px cards, 8 px buttons, layered surfaces (`bg` < `surface` < `surface2`, darker `surface3` sidebar), subtle borders, extra tokens `accent_soft`, `hover`, `pressed`, `surface3`. Primary buttons are accent-filled, others are ghost. Selected nav item is a pill with accent-tint background and accent text. Font: Segoe UI Variable / Segoe UI.
- Icons: Lucide-style stroke icons drawn from inline SVG in `ui/icons.py` (`icon(name, color, size)`); buttons get theirs via `set_button_icon` and are recoloured on theme change by `icons.apply_theme`. The sidebar theme toggle shows the mode it switches to ("Light mode" / "Dark mode").
- Left sidebar (232 px) navigation: Overview, Display Settings, Display Arrangement, Remote View, About.
- Pages: `h1` title, muted hint line, content, action row. Margins 28 px, spacing 12 px.
- An action bar with Cancel / Apply Changes appears only when there are pending edits.

## Interaction principles
- Nothing touches Windows until the user presses Apply; mode buttons confirm first.
- Every risky change is followed by a countdown with a clear way back.
- Plain language in all user-visible text; errors are readable (`DisplayError`).

## Remote View page
```
Remote View
Watch one of your extended displays here and click, drag and scroll on it ...
[ Display 2 - model v ]                         [ Take control ]
+--------------------------------------------------------------+
|                                                              |
|              live picture of the monitor (letterboxed)       |
|                                                              |
+--------------------------------------------------------------+
Click Take control (or left-click the picture), then use the mouse and keyboard on the display. Press Space to release.
```
- Taking control moves the real cursor onto the display and locks it there. The picture draws the cursor position.
- While controlling the preview border turns the accent colour (3 px) and the status line gives the Space hint.
- Warnings shown on the page: Space could not be reserved (control does not start), admin windows cannot be controlled,
  a black picture can be protected video or the lock screen, and "this is the display Display Manager is on".

## Behaviour details
- Clicks in the letterbox bars are ignored.
- Hover, click, drag and typing are native (the real cursor is on the target); nothing is injected.
- Space is the only release while controlling. It cannot be typed while controlling, and there is no on-screen release button.
- Leaving the page, changing the picker, unplugging the monitor, closing or hiding the window ends control.
