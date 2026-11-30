"""Remote View coordinate maths: letterbox a monitor image into a preview box and map points back."""
from __future__ import annotations


def fit_rect(src_w: int, src_h: int, box_w: int, box_h: int) -> tuple[float, float, float, float]:
    """Return (x, y, w, h) of the source image scaled to fit and centred in the box."""
    scale = min(box_w / src_w, box_h / src_h)
    w = src_w * scale
    h = src_h * scale
    x = (box_w - w) / 2
    y = (box_h - h) / 2
    return x, y, w, h


def widget_to_monitor(
    px: float,
    py: float,
    box_w: int,
    box_h: int,
    mon_x: int,
    mon_y: int,
    mon_w: int,
    mon_h: int,
) -> tuple[int, int] | None:
    """Map a preview point to virtual-desktop pixels, or None when it lands in a letterbox bar."""
    ix, iy, iw, ih = fit_rect(mon_w, mon_h, box_w, box_h)
    if not (ix <= px < ix + iw and iy <= py < iy + ih):
        return None
    rel_x = (px - ix) / iw
    rel_y = (py - iy) / ih
    x = mon_x + int(rel_x * mon_w)
    y = mon_y + int(rel_y * mon_h)
    x = max(mon_x, min(x, mon_x + mon_w - 1))
    y = max(mon_y, min(y, mon_y + mon_h - 1))
    return x, y


def monitor_to_widget(
    px: float,
    py: float,
    box_w: int,
    box_h: int,
    mon_x: int,
    mon_y: int,
    mon_w: int,
    mon_h: int,
) -> tuple[float, float] | None:
    """Map a virtual-desktop point on the monitor to preview-box pixels (inverse of widget_to_monitor).

    Returns None when the point lies outside the monitor rectangle.
    """
    if not (mon_x <= px < mon_x + mon_w and mon_y <= py < mon_y + mon_h):
        return None
    ix, iy, iw, ih = fit_rect(mon_w, mon_h, box_w, box_h)
    x = ix + (px - mon_x) / mon_w * iw
    y = iy + (py - mon_y) / mon_h * ih
    return x, y
