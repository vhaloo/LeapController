"""Convert palm and fingertip poses into timed mouse gestures."""

from __future__ import annotations

import math
import time
from dataclasses import dataclass, field
from enum import Enum, auto

from .config_manager import ConfigManager
from .tracking import Hand, Point


class GestureType(Enum):
    LEFT_CLICK = auto()
    RIGHT_CLICK = auto()
    DRAG_START = auto()
    DRAG_END = auto()
    SCROLL = auto()
    ZOOM = auto()
    PAN_START = auto()
    PAN_MOVE = auto()
    PAN_END = auto()
    MODE_CHANGE = auto()
    EXIT_REQUEST = auto()


@dataclass(frozen=True, slots=True)
class GestureEvent:
    gesture_type: GestureType
    data: dict = field(default_factory=dict)


def _finger_distance(hand: Hand, finger: int) -> float:
    if len(hand.fingers) <= finger or not hand.fingers[0] or not hand.fingers[finger]:
        return math.inf
    return math.dist(hand.fingers[0][-1], hand.fingers[finger][-1])


@dataclass
class _Pinch:
    strength: float | None = None
    armed: bool = False
    pressed_at: float | None = None

    def update(self, value: float, engage: float, release: float, retention: float, now: float) -> tuple[bool, bool]:
        if self.strength is not None:
            value = retention * self.strength + (1 - retention) * value
        self.strength = value
        was_pressed = self.pressed_at is not None
        if value <= release:
            self.armed = True
            self.pressed_at = None
            return False, was_pressed
        if self.armed and not was_pressed and value >= engage:
            self.pressed_at = now
            return True, False
        return False, False


class GestureEngine:
    """Handle clicks, drags, two-hand poses, and loss of hand identity."""

    def __init__(self, config: ConfigManager):
        self.config = config
        self.reset()

    def reset(self) -> None:
        self.mode = "cursor"
        self._keys: tuple[int | None, int | None] = (None, None)
        self._last_time: float | None = None
        self._left_neutral = self._right_neutral = False
        self._clear_mode()

    def _clear_mode(self) -> None:
        self._left = _Pinch()
        self._right = _Pinch()
        self._dragging = False
        self._panning = False
        self._previous: Point | None = None
        self._distance: float | None = None
        self._fist_anchor: tuple[Point, Point] | None = None
        self._fists_since: float | None = None

    def get_current_mode(self) -> str:
        return self.mode

    @property
    def aim_locked(self) -> bool:
        return (self._left.pressed_at is not None and not self._dragging) or self._right.pressed_at is not None

    @property
    def action(self) -> str:
        if self._dragging:
            return "Drag"
        if self._left.pressed_at is not None:
            return "Pinch"
        if self._right.pressed_at is not None:
            return "Right pinch"
        return self.mode.title()

    def process_frame(
        self, primary: Hand | None, secondary: Hand | None, now: float | None = None,
    ) -> list[GestureEvent]:
        now = time.monotonic() if now is None else now
        g = self.config.get("gestures")
        dt = 1 / 60 if self._last_time is None else min(0.1, max(0.001, now - self._last_time))
        self._last_time = now
        retention = g["pinch_smoothing"] ** (dt * 60)
        mode = self._choose_mode(primary, secondary, g)
        keys = (primary.id if primary else None, secondary.id if secondary else None)
        events: list[GestureEvent] = []

        if (mode != self.mode or keys[0] != self._keys[0]
                or (keys[1] != self._keys[1] and mode != "cursor")):
            if self._dragging:
                events.append(GestureEvent(GestureType.DRAG_END))
            if self._panning:
                events.append(GestureEvent(GestureType.PAN_END))
            self._clear_mode()
            if mode != self.mode:
                self.mode = mode
                events.append(GestureEvent(GestureType.MODE_CHANGE, {"mode": mode}))
        elif keys[1] != self._keys[1] and g["right_click_finger"] == "left_hand":
            self._right = _Pinch()
        if keys[0] != self._keys[0]:
            self._left_neutral = False
        if keys[1] != self._keys[1]:
            self._right_neutral = False
        if mode != "cursor":
            self._left_neutral = bool(primary and primary.grab < g["grab_threshold"] and
                                      (self._left_neutral or primary.pinch <= g["pinch_release"]))
            self._right_neutral = bool(secondary and secondary.grab < g["grab_threshold"] and
                                       (self._right_neutral or secondary.pinch <= g["pinch_release"]))
        elif self._keys[0] == keys[0]:
            self._left.armed |= self._left_neutral and g["click_mode"] == "pinch"
            if g["right_click_finger"] == "left_hand":
                self._right.armed |= self._right_neutral
            self._left_neutral = self._right_neutral = False
        self._keys = keys

        if primary is None:
            return events
        if mode == "cursor":
            events.extend(self._clicks(primary, secondary, g, retention, now))
        else:
            assert secondary is not None
            events.extend(self._two_hands(primary.palm, secondary.palm, g, now))
        return events

    def _choose_mode(self, primary: Hand | None, secondary: Hand | None, g: dict) -> str:
        if not g["two_hands"] or primary is None or secondary is None:
            return "cursor"
        primary_fist = primary.grab >= g["grab_threshold"]
        secondary_fist = secondary.grab >= g["grab_threshold"]
        # Keep a click or wall drag under the hand's control.
        if self._dragging or (self.aim_locked and self.mode == "cursor"):
            return "cursor"
        if primary_fist and secondary_fist:
            return "zoom"

        engage, open_limit = g["pinch_engage"], g["open_threshold"]
        if self.mode == "scroll":
            secondary_fist = secondary.grab >= max(open_limit + 0.05, g["grab_threshold"] - 0.12)
        if self.mode == "pan":
            open_limit = min(g["grab_threshold"] - 0.05, open_limit + 0.10)
        primary_open = primary.grab <= open_limit and primary.pinch < engage
        secondary_open = secondary.grab <= open_limit and secondary.pinch < engage
        if secondary_fist and primary_open:
            return "scroll"
        if primary_open and secondary_open:
            return "pan"
        return "cursor"

    def _clicks(self, hand: Hand, other: Hand | None, g: dict, retention: float, now: float) -> list[GestureEvent]:
        events: list[GestureEvent] = []
        engage, release = g["pinch_engage"], g["pinch_release"]
        index_distance = _finger_distance(hand, 1)
        middle_distance = _finger_distance(hand, 2)
        # LeapC reports pinch strength for the thumb and any finger.
        middle_strength = max(0.0, min(1.0, (60 - middle_distance) / 40))
        middle_wins = middle_strength > release and middle_distance + 5 < index_distance
        index_strength = min(hand.pinch, max(0.0, (65 - index_distance) / 45)) if math.isfinite(index_distance) else hand.pinch
        if middle_wins and self._left.pressed_at is None:
            index_strength = 0.0

        if hand.grab >= g["grab_threshold"]:
            if self._dragging:
                events.append(GestureEvent(GestureType.DRAG_END))
            self._left, self._right = _Pinch(), _Pinch()
            self._dragging = False
            return events

        if g["click_mode"] == "wall":
            threshold = g["wall_z_threshold"]
            if hand.palm.z >= threshold + g["wall_z_hysteresis"]:
                self._left.armed = True
                if self._dragging:
                    self._dragging = False
                    events.append(GestureEvent(GestureType.DRAG_END))
            elif self._left.armed and not self._dragging and hand.palm.z <= threshold:
                self._dragging = True
                self._right = _Pinch()
                events.append(GestureEvent(GestureType.DRAG_START))
        else:
            press, released = self._left.update(index_strength, engage, release, retention, now)
            if press:
                self._right = _Pinch()
            if released:
                events.append(GestureEvent(GestureType.DRAG_END if self._dragging else GestureType.LEFT_CLICK))
                self._dragging = False
            elif not self._dragging and self._left.pressed_at is not None:
                if now - self._left.pressed_at >= g["drag_delay"]:
                    self._dragging = True
                    events.append(GestureEvent(GestureType.DRAG_START))

        if events or self._left.pressed_at is not None or self._dragging:
            self._right = _Pinch()
            return events

        if g["right_click_finger"] == "middle":
            right = middle_strength if (middle_wins or self._right.pressed_at is not None) else 0.0
        elif g["right_click_finger"] == "left_hand" and other and other.grab < g["grab_threshold"]:
            right = other.pinch
        else:
            self._right = _Pinch()
            return events
        _, released = self._right.update(right, engage, release, retention, now)
        if released:
            events.append(GestureEvent(GestureType.RIGHT_CLICK))
        return events

    def _two_hands(self, primary: Point, secondary: Point, g: dict, now: float) -> list[GestureEvent]:
        if self.mode == "scroll":
            previous = self._previous
            self._previous = primary
            if previous is not None:
                return [GestureEvent(GestureType.SCROLL, {"amount": (primary.y - previous.y) * g["scroll_sensitivity"]})]
        elif self.mode == "pan":
            center = Point((primary.x + secondary.x) / 2, (primary.y + secondary.y) / 2)
            if self._previous is None:
                self._previous = center
                return []
            dx, dy = center.x - self._previous.x, center.y - self._previous.y
            if not self._panning and math.hypot(dx, dy) < 2.5:
                return []
            self._previous = center
            events = [] if self._panning else [GestureEvent(GestureType.PAN_START)]
            self._panning = True
            amount = g["pan_sensitivity"]
            events.append(GestureEvent(GestureType.PAN_MOVE, {"delta": (dx * amount, -dy * amount)}))
            return events
        elif self.mode == "zoom":
            if g["exit_enabled"] and self._hold_fists(primary, secondary, g, now):
                return [GestureEvent(GestureType.EXIT_REQUEST)]
            distance = math.dist(primary, secondary)
            previous = self._distance
            self._distance = distance
            if previous is not None:
                return [GestureEvent(GestureType.ZOOM, {"amount": (distance - previous) * g["zoom_sensitivity"]})]
        return []

    def _hold_fists(self, primary: Point, secondary: Point, g: dict, now: float) -> bool:
        palms = (primary, secondary)
        if self._fist_anchor is None or any(
            math.dist(a, b) > g["exit_stillness_threshold"] for a, b in zip(palms, self._fist_anchor)
        ):
            self._fist_anchor = palms
            self._fists_since = now
        assert self._fists_since is not None
        if now - self._fists_since >= g["exit_hold_time"]:
            self._fists_since = now
            return True
        return False
