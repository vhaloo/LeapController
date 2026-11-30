"""Map hand poses to display coordinates and apply Windows mouse input."""

from __future__ import annotations

import ctypes
import logging
import math
import threading
import time
from collections.abc import Callable

from .config_manager import ConfigManager
from .gestures import GestureEngine, GestureEvent, GestureType
from .tracking import Hand, Point
from .utils import Rect, combined_rect, display_rects, foreground_title

logger = logging.getLogger("LeapController.input")


class WindowsMouse:
    def __init__(self):
        from pynput.keyboard import Controller as Keyboard, Key
        from pynput.mouse import Button, Controller as Mouse

        self.mouse = Mouse()
        self.keyboard = Keyboard()
        self.control = Key.ctrl_l
        self.buttons = {"left": Button.left, "right": Button.right, "middle": Button.middle}

    def move_to(self, point: tuple[int, int]) -> None:
        self.mouse.position = point

    def move(self, dx: int, dy: int) -> None:
        self.mouse.move(dx, dy)

    def press(self, button: str) -> None:
        self.mouse.press(self.buttons[button])

    def release(self, button: str) -> None:
        self.mouse.release(self.buttons[button])

    def click(self, button: str) -> None:
        # Windows recognizes ordinary nearby clicks as a double-click.
        self.mouse.click(self.buttons[button])

    def wheel(self, steps: int, zoom: bool = False) -> None:
        if zoom and not ctypes.windll.user32.GetAsyncKeyState(0x11) & 0x8000:
            self.keyboard.press(self.control)
            try:
                self.mouse.scroll(0, steps)
            finally:
                self.keyboard.release(self.control)
        else:
            self.mouse.scroll(0, steps)


class CursorMapper:
    """Map millimeters to a display and reduce jitter with velocity-adaptive smoothing."""

    def __init__(self, config: ConfigManager, displays: list[Rect] | None = None):
        self.config = config
        self._fixed_displays = displays
        self.refresh()

    def refresh(self) -> None:
        self.displays = self._fixed_displays or display_rects()
        self.selected = self.displays if self.config.get("cursor.display") == "all" else self.displays[:1]
        self.bounds = combined_rect(self.selected)
        self.reset()

    def reset(self) -> None:
        self._raw: tuple[float, float] | None = None
        self._filtered: tuple[float, float] | None = None
        self._previous_time: float | None = None
        self._speed = 0.0
        self.position: tuple[int, int] | None = None

    def _position(self, palm: Point, cursor: dict) -> tuple[float, float]:
        box = self.config.get("interaction_box")
        x = (palm.x - box["x_min"]) / (box["x_max"] - box["x_min"])
        y = (box["y_max"] - palm.y) / (box["y_max"] - box["y_min"])
        exponent = 1 / cursor["acceleration"]
        x = self._axis(x, cursor["sensitivity_x"], exponent)
        y = self._axis(y, cursor["sensitivity_y"], exponent)
        return self.bounds.x + x * (self.bounds.width - 1), self.bounds.y + y * (self.bounds.height - 1)

    @staticmethod
    def _axis(value: float, gain: float, exponent: float) -> float:
        centered = min(1.0, max(-1.0, 2 * value - 1))
        curved = math.copysign(abs(centered) ** exponent, centered) * gain
        return min(1.0, max(0.0, (curved + 1) / 2))

    def map(self, palm: Point, now: float) -> tuple[int, int] | None:
        cursor = self.config.get("cursor")
        raw = self._position(palm, cursor)
        smoothing = cursor["smoothing"]
        if self._filtered is not None and self._raw is not None and self._previous_time is not None and smoothing:
            dt = min(0.1, max(0.001, now - self._previous_time))
            diagonal = max(1.0, math.hypot(self.bounds.width, self.bounds.height))
            speed = math.dist(raw, self._raw) / (dt * diagonal)
            self._speed += (speed - self._speed) * (1 - math.exp(-2 * math.pi * 4 * dt))
            cutoff = 2 + 26 * (1 - smoothing) ** 2 + 9 * self._speed
            weight = 1 - math.exp(-2 * math.pi * cutoff * dt)
            filtered = tuple(before + weight * (after - before) for before, after in zip(self._filtered, raw))
        else:
            filtered = raw
        self._raw, self._filtered, self._previous_time = raw, filtered, now
        mapped = self.bounds.clamp(*filtered)
        if cursor["confined_to_screen"] and len(self.selected) > 1:
            mapped = min((r.clamp(*filtered) for r in self.selected), key=lambda p: math.dist(p, filtered))
        # A dead zone must still let the user reach the exact edge of the screen.
        touches_edge = any(
            r.x <= mapped[0] < r.x + r.width and r.y <= mapped[1] < r.y + r.height
            and (mapped[0] in (r.x, r.x + r.width - 1) or mapped[1] in (r.y, r.y + r.height - 1))
            for r in self.selected
        )
        if self.position is None or math.dist(mapped, self.position) > cursor["dead_zone"] or (
            touches_edge and mapped != self.position and self.bounds.clamp(*raw) == mapped
        ):
            self.position = mapped
            return mapped
        return None


class LeapMouseController:
    """Serialize frame processing, input pause, and button release."""

    def __init__(
        self,
        config: ConfigManager,
        gesture_engine: GestureEngine,
        on_status_change: Callable[[dict], None] | None = None,
        *,
        mouse=None,
        displays: list[Rect] | None = None,
        target_window: str | None = None,
    ):
        self.config = config
        self.gesture_engine = gesture_engine
        self.mapper = CursorMapper(config, displays)
        self.mouse = WindowsMouse() if mouse is None else mouse
        self._status = on_status_change or (lambda _: None)
        self._lock = threading.RLock()
        self._enabled = config.get("general.enabled")
        self.target_window = target_window.casefold() if target_window else ""
        self.waiting_for_window = False
        self.hands: tuple[Hand, ...] = ()
        self.primary: Hand | None = None
        self._buttons: set[str] = set()
        self._wheel = 0.0
        self._pan = (0.0, 0.0)
        self._last_click: tuple[float, tuple[int, int]] | None = None
        self._output_position: tuple[int, int] | None = None
        self._last_action = ""
        self._last_action_until = 0.0

    def set_enabled(self, enabled: bool) -> None:
        with self._lock:
            self._enabled = enabled
            if not enabled:
                self.release_all()

    def switch_mouse(self, mouse, target_window: str | None = None) -> None:
        with self._lock:
            self.set_enabled(False)
            self.mouse = mouse
            self.target_window = target_window.casefold() if target_window else ""
            self.waiting_for_window = False

    def is_enabled(self) -> bool:
        return self._enabled

    def release_all(self) -> None:
        with self._lock:
            for button in tuple(self._buttons):
                try:
                    self._release(button)
                except Exception:
                    logger.exception("Could not release %s button", button)
            self.gesture_engine.reset()
            self.mapper.reset()
            self._wheel = 0.0
            self._pan = (0.0, 0.0)
            self._last_click = None
            self._output_position = None
            self._last_action = ""

    def refresh_displays(self) -> None:
        with self._lock:
            self.release_all()
            self.mapper.refresh()

    def clear_frame(self) -> None:
        with self._lock:
            self.hands, self.primary = (), None
            self.waiting_for_window = False
            self.release_all()

    def _pick_hand(self, side: str, hands: tuple[Hand, ...]) -> Hand | None:
        for hand in hands:
            if self.primary and hand.id == self.primary.id and hand.side == side:
                return hand
        return next((hand for hand in hands if hand.side == side), None)

    def process_frame(self, hands: tuple[Hand, ...], now: float | None = None) -> None:
        now = time.monotonic() if now is None else now
        with self._lock:
            old_primary = self.primary
            self.hands = hands
            preferred = self.config.get("cursor.preferred_hand")
            primary = self._pick_hand(preferred, hands)
            secondary = self._pick_hand("left" if preferred == "right" else "right", hands)
            self.primary, other = (primary, secondary) if primary else (secondary, None)
            self.waiting_for_window = bool(self.target_window and self.target_window not in foreground_title().casefold())
            if not self._enabled or self.waiting_for_window or self.primary is None:
                if self._buttons or self._output_position is not None:
                    self.release_all()
                return

            if old_primary is not None and old_primary.id != self.primary.id:
                self.release_all()
            was_locked = self.gesture_engine.aim_locked
            events = self.gesture_engine.process_frame(self.primary, other, now)
            # Release a pan button before repositioning the cursor in the new mode.
            for event in events:
                if event.gesture_type in (GestureType.PAN_END, GestureType.DRAG_END, GestureType.MODE_CHANGE):
                    self._dispatch(event, now)
            if self.gesture_engine.mode == "cursor":
                if self._output_position is None or not (was_locked or self.gesture_engine.aim_locked):
                    if (point := self.mapper.map(self.primary.palm, now)) is not None:
                        self.mouse.move_to(point)
                        self._output_position = point
            for event in events:
                if event.gesture_type not in (GestureType.PAN_END, GestureType.DRAG_END, GestureType.MODE_CHANGE):
                    self._dispatch(event, now)

    def get_status(self) -> dict:
        with self._lock:
            action = self.gesture_engine.action
            if self._last_action and time.monotonic() < self._last_action_until:
                action = self._last_action
            return {
                "enabled": self._enabled, "mode": self.gesture_engine.mode, "action": action,
                "hands": self.hands, "primary": self.primary, "bounds": self.mapper.bounds,
                "pointer": self._output_position, "waiting_for_window": self.waiting_for_window,
            }

    def _press(self, button: str) -> None:
        if button not in self._buttons:
            self._buttons.add(button)
            self.mouse.press(button)

    def _release(self, button: str) -> None:
        if button in self._buttons:
            self.mouse.release(button)
            self._buttons.remove(button)

    def _dispatch(self, event: GestureEvent, now: float) -> None:
        kind, data = event.gesture_type, event.data
        if kind == GestureType.LEFT_CLICK:
            self._click_left(now)
            self._show_action("Click")
            self._status({"click": True})
        elif kind == GestureType.RIGHT_CLICK:
            self.mouse.click("right")
            self._show_action("Right click")
            self._status({"click": True})
        elif kind == GestureType.DRAG_START:
            self._press("left")
            self._status({"drag_start": True})
        elif kind == GestureType.DRAG_END:
            self._release("left")
            self._status({"drag_end": True})
        elif kind in (GestureType.SCROLL, GestureType.ZOOM):
            amount = self._wheel + data["amount"]
            steps = math.trunc(amount)
            self._wheel = amount - steps
            if steps:
                self.mouse.wheel(steps, zoom=kind == GestureType.ZOOM)
        elif kind == GestureType.PAN_START:
            self._press("middle")
        elif kind == GestureType.PAN_MOVE:
            dx, dy = (a + b for a, b in zip(self._pan, data["delta"]))
            x, y = math.trunc(dx), math.trunc(dy)
            self._pan = dx - x, dy - y
            if x or y:
                self.mouse.move(x, y)
        elif kind == GestureType.PAN_END:
            self._release("middle")
        elif kind == GestureType.MODE_CHANGE:
            self._wheel = 0.0
            self._pan = (0.0, 0.0)
            self._last_click = None
            if data["mode"] != "cursor":
                self.mapper.reset()
            self._status({"mode_changed": data["mode"]})
        elif kind == GestureType.EXIT_REQUEST:
            self.set_enabled(False)
            self._status({"exit_requested": True})

    def _show_action(self, action: str) -> None:
        self._last_action = action
        self._last_action_until = time.monotonic() + 0.6

    def _click_left(self, now: float) -> None:
        point = self._output_position
        if self._last_click and point:
            elapsed, earlier = now - self._last_click[0], self._last_click[1]
            window = self.config.get("gestures.double_click_window")
            if isinstance(self.mouse, WindowsMouse):
                window = min(window, ctypes.windll.user32.GetDoubleClickTime() / 1000)
            if elapsed <= window and math.dist(earlier, point) <= 7:
                self.mouse.move_to(earlier)
                self._output_position = point = earlier
        self.mouse.click("left")
        self._last_click = (now, point) if point is not None else None
