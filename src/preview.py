"""Generate repeatable hand poses for a practice session without camera or mouse input."""

from __future__ import annotations

import math

from .tracking import Hand, Point


class PreviewMouse:
    """Keep generated input inside the practice window."""

    def __init__(self):
        self.position = (0, 0)

    def move_to(self, point: tuple[int, int]):
        self.position = point

    def move(self, x: int, y: int):
        self.position = self.position[0] + x, self.position[1] + y

    def click(self, _button): pass

    def press(self, _button): pass

    def release(self, _button): pass

    def wheel(self, _steps, zoom=False): pass


def demo_hand(side: str, palm: Point, *, pinch: float = 0, grab: float = 0) -> Hand:
    sign = 1 if side == "right" else -1
    offsets = ((-24, 30), (-14, 64), (1, 73), (16, 63), (29, 47))
    fingers = []
    for number, (dx, dy) in enumerate(offsets):
        if grab:
            dy *= 0.42
        if pinch and number in (0, 1):
            dx, dy = dx * (1 - pinch) - 21 * pinch, dy * (1 - pinch) + 34 * pinch
        fingers.append(tuple(
            Point(palm.x + sign * dx * part, palm.y + dy * part, palm.z)
            for part in (0.12, 0.37, 0.63, 0.82, 1)
        ))
    return Hand(11 if side == "right" else 12, side, palm, pinch, grab, tuple(fingers))


def demo_frame(seconds: float, preferred: str = "right") -> tuple[Hand, ...]:
    t = seconds % 13
    other = "left" if preferred == "right" else "right"
    if t < 4:
        palm = Point(48 * math.sin(t * 1.6), 224 + 25 * math.sin(t * 3), 8)
        pinch = 1.0 if 2.15 < t < 2.30 or 2.64 < t < 3.45 else 0.0
        return (demo_hand(preferred, palm, pinch=pinch),)
    if t < 7:
        y = 215 + 55 * math.sin((t - 4) * 2)
        return (demo_hand(preferred, Point(60, y)), demo_hand(other, Point(-72, 213), grab=1.0))
    if t < 10:
        x = 30 * math.sin((t - 7) * 2.2)
        y = 213 + 30 * math.sin((t - 7) * 1.4)
        return (demo_hand(preferred, Point(x + 53, y)), demo_hand(other, Point(x - 65, y)))
    gap = 82 + 32 * math.sin((t - 10) * 2.0)
    return (demo_hand(preferred, Point(gap, 220), grab=1.0),
            demo_hand(other, Point(-gap, 220), grab=1.0))
