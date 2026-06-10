"""
Leap Motion mouse controller module.

Maps hand tracking data from the Ultraleap SDK into mouse movements,
clicks, drags, scrolls, and other desktop input events.
"""

from __future__ import annotations

import logging
import math
import threading
import time
from typing import TYPE_CHECKING, Any, Callable, Optional, Tuple

from pynput.mouse import Button, Controller as MouseController

try:
    from screeninfo import get_monitors

    _monitors = get_monitors()
    _SCREEN_W = _monitors[0].width
    _SCREEN_H = _monitors[0].height
except Exception:
    _SCREEN_W = 1920
    _SCREEN_H = 1080

try:
    import leap
except ImportError:
    leap = None

# Establish a dynamic base class to avoid __class__ closure cell mismatch when calling super() in methods
_BaseListener = leap.Listener if leap is not None else object

if TYPE_CHECKING:
    from .config_manager import ConfigManager
    from .gestures import GestureEngine, GestureEvent

logger = logging.getLogger(__name__)


class LeapMouseController(_BaseListener):
    """Receives Leap tracking data and drives the system mouse.

    This is a ``leap.Listener`` subclass when the SDK is available,
    otherwise it is a plain class (so the module can still be imported
    for testing/development without the SDK).

    Parameters
    ----------
    config : ConfigManager
        Application configuration.
    gesture_engine : GestureEngine
        Engine that converts raw hand data into gesture events.
    on_hand_update : callable, optional
        ``fn(hands_data: list[dict])`` called each frame with
        simplified hand data suitable for overlay rendering.
    on_status_change : callable, optional
        ``fn(status: dict)`` called when something noteworthy happens
        (mode change, connection, click, drag, exit request, etc.).
    """

    def __init__(
        self,
        config: ConfigManager,
        gesture_engine: GestureEngine,
        on_hand_update: Optional[Callable] = None,
        on_status_change: Optional[Callable] = None,
    ) -> None:
        if leap is not None:
            super().__init__()
        self.config = config
        self.gesture_engine = gesture_engine
        self._on_hand_update = on_hand_update
        self._on_status_change = on_status_change

        self._mouse = MouseController()
        self._enabled = True
        self._connected = False
        self._tracking = False

        # Cursor smoothing state
        self._smoothed_x: Optional[float] = None
        self._smoothed_y: Optional[float] = None

        # Button state
        self._left_pressed = False
        self._middle_pressed = False

        # Target window filtering
        self._target_window: Optional[str] = None
        self._window_active = True

        # Screen dimensions
        self._screen_w = _SCREEN_W
        self._screen_h = _SCREEN_H

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def set_enabled(self, enabled: bool) -> None:
        """Enable or disable tracking."""
        if not enabled:
            self.release_all()
        self._enabled = enabled
        logger.info("Tracking %s", "enabled" if enabled else "disabled")

    def is_enabled(self) -> bool:
        """Return whether tracking is currently enabled."""
        return self._enabled

    def release_all(self) -> None:
        """Release any held mouse buttons."""
        if self._left_pressed:
            try:
                self._mouse.release(Button.left)
            except Exception:
                pass
            self._left_pressed = False
        if self._middle_pressed:
            try:
                self._mouse.release(Button.middle)
            except Exception:
                pass
            self._middle_pressed = False
        self.gesture_engine.reset()

    def set_target_window(self, name: Optional[str]) -> None:
        """Set the target window filter (None = all windows)."""
        self._target_window = name

    def get_status(self) -> dict:
        """Return a snapshot of current controller status."""
        return {
            "is_connected": self._connected,
            "is_tracking": self._tracking,
            "enabled": self._enabled,
            "current_mode": self.gesture_engine.get_current_mode(),
            "screen": f"{self._screen_w}x{self._screen_h}",
        }

    def get_hand_data_for_overlay(self) -> list:
        """Return the most recent simplified hand data for overlay rendering.

        Returns a list of dicts, one per hand::

            {"palm": {"x": float, "y": float, "z": float},
             "fingers": [{"joints": [{"x","y","z"}, ...]}, ...],
             "type": "left" | "right",
             "grab_strength": float,
             "pinch_strength": float,
             "confidence": float}
        """
        return self._last_hand_data

    # ------------------------------------------------------------------
    # Coordinate mapping
    # ------------------------------------------------------------------

    def _map_to_screen(self, palm_x: float, palm_y: float) -> Tuple[int, int]:
        """Map Leap palm coordinates to screen pixel coordinates."""
        x_min = self.config.get("interaction_box.x_min", -150)
        x_max = self.config.get("interaction_box.x_max", 150)
        y_min = self.config.get("interaction_box.y_min", 100)
        y_max = self.config.get("interaction_box.y_max", 350)
        
        # Split X/Y sensitivity support with global fallback
        global_sens = self.config.get("cursor.sensitivity", 1.5)
        sensitivity_x = self.config.get("cursor.sensitivity_x", global_sens)
        sensitivity_y = self.config.get("cursor.sensitivity_y", global_sens)

        # Normalise to [0, 1]
        norm_x = (palm_x - x_min) / (x_max - x_min) if x_max != x_min else 0.5
        norm_y = (palm_y - y_min) / (y_max - y_min) if y_max != y_min else 0.5

        norm_x = max(0.0, min(1.0, norm_x))
        norm_y = max(0.0, min(1.0, norm_y))

        # Apply sensitivity around centre
        centre = 0.5
        norm_x = centre + (norm_x - centre) * sensitivity_x
        norm_y = centre + (norm_y - centre) * sensitivity_y

        norm_x = max(0.0, min(1.0, norm_x))
        norm_y = max(0.0, min(1.0, norm_y))

        # To screen pixels (Y inverted: higher hand = higher on screen)
        screen_x = int(norm_x * self._screen_w)
        screen_y = int((1.0 - norm_y) * self._screen_h)

        return screen_x, screen_y

    def _smooth_position(self, sx: int, sy: int) -> Tuple[int, int]:
        """Apply exponential smoothing to cursor position."""
        smoothing = self.config.get("cursor.smoothing", 0.3)
        alpha = 1.0 - smoothing

        if self._smoothed_x is None:
            self._smoothed_x = float(sx)
            self._smoothed_y = float(sy)
            return sx, sy

        self._smoothed_x = alpha * sx + smoothing * self._smoothed_x
        self._smoothed_y = alpha * sy + smoothing * self._smoothed_y

        return int(self._smoothed_x), int(self._smoothed_y)

    # ------------------------------------------------------------------
    # Hand data extraction for overlay
    # ------------------------------------------------------------------
    _last_hand_data: list = []

    def _extract_hand_data(self, hands) -> list:
        """Convert raw leap hand objects into simplified dicts."""
        result = []
        for hand in hands:
            fingers = []
            for digit in hand.digits:
                joints = []
                for bone in digit.bones:
                    joints.append(
                        {"x": bone.prev_joint.x, "y": bone.prev_joint.y, "z": bone.prev_joint.z}
                    )
                # Add the tip (next_joint of the distal bone)
                if digit.bones:
                    last = digit.bones[-1]
                    joints.append(
                        {"x": last.next_joint.x, "y": last.next_joint.y, "z": last.next_joint.z}
                    )
                fingers.append({"joints": joints})

            hand_type = "left" if hand.type == leap.HandType.Left else "right"
            result.append(
                {
                    "palm": {
                        "x": hand.palm.position.x,
                        "y": hand.palm.position.y,
                        "z": hand.palm.position.z,
                    },
                    "fingers": fingers,
                    "type": hand_type,
                    "grab_strength": hand.grab_strength,
                    "pinch_strength": hand.pinch_strength,
                    "confidence": getattr(hand, "confidence", 1.0),
                }
            )
        return result

    # ------------------------------------------------------------------
    # Gesture -> mouse action execution
    # ------------------------------------------------------------------

    def _execute_gesture(self, event: GestureEvent) -> None:
        """Translate a GestureEvent into a mouse action."""
        from .gestures import GestureType

        gt = event.gesture_type
        data = event.data or {}
        status = {}

        if gt == GestureType.LEFT_CLICK:
            self._mouse.click(Button.left, 1)
            status["click"] = True
            logger.debug("Click")

        elif gt == GestureType.DOUBLE_CLICK:
            self._mouse.click(Button.left, 2)
            status["click"] = True
            logger.debug("Double-click")

        elif gt == GestureType.RIGHT_CLICK:
            self._mouse.click(Button.right, 1)
            status["click"] = True
            logger.debug("Right-click")

        elif gt == GestureType.DRAG_START:
            if not self._left_pressed:
                self._mouse.press(Button.left)
                self._left_pressed = True
                status["drag_start"] = True
                logger.debug("Drag start")

        elif gt == GestureType.DRAG_END:
            if self._left_pressed:
                self._mouse.release(Button.left)
                self._left_pressed = False
                status["drag_end"] = True
                logger.debug("Drag end")

        elif gt == GestureType.SCROLL:
            amount = data.get("scroll_amount", 0)
            if amount != 0:
                self._mouse.scroll(0, amount)

        elif gt == GestureType.ZOOM:
            amount = data.get("zoom_delta", 0)
            if amount != 0:
                self._mouse.scroll(0, amount)

        elif gt == GestureType.PAN_START:
            if not self._middle_pressed:
                self._mouse.press(Button.middle)
                self._middle_pressed = True
                logger.debug("Pan start")

        elif gt == GestureType.PAN_MOVE:
            dx = data.get("dx", 0)
            dy = data.get("dy", 0)
            if dx != 0 or dy != 0:
                self._mouse.move(int(dx), int(dy))

        elif gt == GestureType.PAN_END:
            if self._middle_pressed:
                self._mouse.release(Button.middle)
                self._middle_pressed = False
                logger.debug("Pan end")

        elif gt == GestureType.MODE_CHANGE:
            mode = data.get("mode", "unknown")
            status["mode_changed"] = mode
            logger.info("Mode -> %s", mode)

        elif gt == GestureType.EXIT_REQUEST:
            status["exit_requested"] = True
            logger.info("Exit gesture detected")

        if status and self._on_status_change:
            try:
                self._on_status_change(status)
            except Exception:
                pass

    # ------------------------------------------------------------------
    # Leap Listener callbacks
    # ------------------------------------------------------------------

    def on_tracking_event(self, event) -> None:
        """Called by the Leap SDK for every tracking frame."""
        if not self._enabled:
            return

        self._tracking = True

        # Separate hands
        left_hand = None
        right_hand = None
        for hand in event.hands:
            if hand.type == leap.HandType.Left:
                left_hand = hand
            elif hand.type == leap.HandType.Right:
                right_hand = hand

        # Handle no hands
        if not event.hands:
            if self._left_pressed or self._middle_pressed:
                self.release_all()
            self._last_hand_data = []
            if self._on_hand_update:
                try:
                    self._on_hand_update([])
                except Exception:
                    pass
            return

        # Extract hand data for overlay
        hand_data = self._extract_hand_data(event.hands)
        self._last_hand_data = hand_data
        if self._on_hand_update:
            try:
                self._on_hand_update(hand_data)
            except Exception:
                pass

        # Move cursor if in cursor mode (prefer right hand, fallback to left hand if it is the only hand)
        mode = self.gesture_engine.get_current_mode()
        active_cursor_hand = right_hand if right_hand is not None else left_hand
        if active_cursor_hand is not None and mode == "cursor":
            sx, sy = self._map_to_screen(
                active_cursor_hand.palm.position.x, active_cursor_hand.palm.position.y
            )
            sx, sy = self._smooth_position(sx, sy)
            self._mouse.position = (sx, sy)

        # Run gesture detection
        gestures = self.gesture_engine.process_frame(left_hand, right_hand)
        for g in gestures:
            self._execute_gesture(g)

    def on_connection_event(self, event) -> None:
        """Called when connected to the Leap service."""
        self._connected = True
        logger.info("Connected to Leap Motion service")
        if self._on_status_change:
            try:
                self._on_status_change({"connected": True})
            except Exception:
                pass

    def on_device_event(self, event) -> None:
        """Called when a device is connected or disconnected."""
        try:
            serial = getattr(event, "device", None)
            logger.info("Leap Motion device event: %s", serial)
        except Exception:
            logger.info("Leap Motion device event")

