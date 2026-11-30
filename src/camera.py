"""Synchronize camera pixels and skeletal poses in the LeapC frame clock."""

from __future__ import annotations

import math
import time
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .tracking import Hand


@dataclass(frozen=True, slots=True)
class Capture:
    device: int
    frame: int
    timestamp: int

    @property
    def key(self) -> tuple[int, int]:
        return self.device, self.frame


@dataclass(frozen=True, slots=True)
class InfraredFrame:
    capture: Capture
    width: int
    height: int
    pixels: bytes = field(repr=False)
    calibration: int


@dataclass(frozen=True, slots=True)
class ProjectedHand:
    side: str
    palm: tuple[float, float] | None
    fingers: tuple[tuple[tuple[float, float] | None, ...], ...]


@dataclass(frozen=True, slots=True)
class CameraPreview:
    image: InfraredFrame
    hands: tuple[ProjectedHand, ...]
    received_at: float


class CaptureMatcher:
    """Keep a small pose history and pair only identical SDK frame/device IDs."""

    def __init__(self):
        self.reset()

    def reset(self) -> None:
        self._poses: dict[tuple[int, int], tuple[Hand, ...]] = {}
        self._pending: InfraredFrame | None = None
        self._pending_at = 0.0

    def pose(self, capture: Capture, hands: tuple[Hand, ...]):
        if self._pending and self._pending.capture.key == capture.key:
            image, self._pending = self._pending, None
            return image, hands
        self._poses[capture.key] = hands
        if len(self._poses) > 16:
            del self._poses[next(iter(self._poses))]
        return None

    def image(self, image: InfraredFrame):
        hands = self._poses.pop(image.capture.key, None)
        if hands is not None:
            return image, hands
        if self._pending is None:
            self._pending = image
            self._pending_at = time.monotonic()
        return None

    def expired_image(self, now: float):
        if self._pending and now - self._pending_at >= 0.1:
            image, self._pending = self._pending, None
            return image, ()
        return None


def camera_ray(
    point: tuple[float, float, float], camera_to_leap: tuple[float, ...],
) -> tuple[float, float] | None:
    """Invert the camera pose, then divide X/Z by camera-local depth (Y)."""
    m = camera_to_leap
    x, y, z = (p - t for p, t in zip(point, m[12:15]))
    horizontal = m[0] * x + m[1] * y + m[2] * z
    depth = m[4] * x + m[5] * y + m[6] * z
    vertical = m[8] * x + m[9] * y + m[10] * z
    if depth <= 1 or not all(map(math.isfinite, (horizontal, depth, vertical))):
        return None
    return horizontal / depth, vertical / depth
