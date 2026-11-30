"""Layout geometry helpers: overlap tests and edge snapping for the arrangement canvas."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Rect:
    x: int
    y: int
    w: int
    h: int

    @property
    def right(self) -> int:
        return self.x + self.w

    @property
    def bottom(self) -> int:
        return self.y + self.h


def overlaps(a: Rect, b: Rect) -> bool:
    return a.x < b.right and b.x < a.right and a.y < b.bottom and b.y < a.bottom


def _clamp(v: int, lo: int, hi: int) -> int:
    return max(lo, min(hi, v))


def _align(v: int, targets: list[int], threshold: int) -> int:
    best = min(targets, key=lambda t: abs(t - v))
    return best if abs(best - v) <= threshold else v


def snap_position(x: int, y: int, w: int, h: int, others: list[Rect],
                  threshold: int = 80) -> tuple[int, int]:
    """Return the closest position to (x, y) where the rect touches a neighbour
    edge without overlapping anything (Windows needs monitors to be adjacent)."""
    if not others:
        return x, y
    candidates: list[tuple[int, int]] = []
    for o in others:
        min_overlap = max(1, min(h, o.h) // 4)
        y_lo, y_hi = o.y - h + min_overlap, o.bottom - min_overlap
        ys = _align(_clamp(y, y_lo, y_hi), [o.y, o.bottom - h, o.y + (o.h - h) // 2], threshold)
        ys = _clamp(ys, y_lo, y_hi)
        candidates += [(o.right, ys), (o.x - w, ys)]

        min_overlap = max(1, min(w, o.w) // 4)
        x_lo, x_hi = o.x - w + min_overlap, o.right - min_overlap
        xs = _align(_clamp(x, x_lo, x_hi), [o.x, o.right - w, o.x + (o.w - w) // 2], threshold)
        xs = _clamp(xs, x_lo, x_hi)
        candidates += [(xs, o.bottom), (xs, o.y - h)]

    valid = [c for c in candidates
             if not any(overlaps(Rect(c[0], c[1], w, h), o) for o in others)]
    if not valid:
        return x, y
    return min(valid, key=lambda c: (c[0] - x) ** 2 + (c[1] - y) ** 2)
