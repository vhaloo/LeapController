"""
Gesture detection engine for LeapController.

Translates raw hand tracking data into discrete gesture events.  The engine
is a stateful finite-state machine that processes one frame at a time and
emits a list of :class:`GestureEvent` objects.

Supported gestures
------------------
- **Left click**   — right-hand pinch with sticky hysteresis
- **Right click**  — left-hand pinch (while right hand absent or open)
- **Double click** — two rapid pinches within the configured window
- **Drag**         — sustained pinch beyond the drag threshold
- **Scroll**       — left fist + right hand open, vertical palm motion
- **Pan**          — both hands open, horizontal/vertical motion
- **Zoom**         — both fists, inter-hand distance change
- **Exit request** — both fists held perfectly still for N seconds
- **Mode change**  — emitted on transitions between modes
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import TYPE_CHECKING, Any, Optional

if TYPE_CHECKING:
    from src.config_manager import ConfigManager

logger = logging.getLogger(__name__)


# ======================================================================
# Public enums & data classes
# ======================================================================

class GestureType(Enum):
    """All recognised gesture types."""
    NONE = auto()
    LEFT_CLICK = auto()
    RIGHT_CLICK = auto()
    DOUBLE_CLICK = auto()
    DRAG_START = auto()
    DRAG_END = auto()
    SCROLL = auto()
    ZOOM = auto()
    PAN_START = auto()
    PAN_MOVE = auto()
    PAN_END = auto()
    MODE_CHANGE = auto()
    EXIT_REQUEST = auto()


@dataclass
class GestureEvent:
    """A single gesture event produced by :meth:`GestureEngine.process_frame`.

    Parameters
    ----------
    gesture_type : GestureType
        Which gesture was detected.
    data : dict | None
        Extra payload — depends on the gesture type.  Common keys:

        - ``scroll_amount`` (float) for SCROLL
        - ``zoom_delta`` (float) for ZOOM
        - ``pan_delta`` (tuple[float, float]) for PAN_MOVE
        - ``mode_name`` (str) for MODE_CHANGE
    """
    gesture_type: GestureType
    data: dict = field(default_factory=dict)


# ======================================================================
# Internal helpers
# ======================================================================

def _palm_y(hand: Any) -> float:
    """Return palm Y position from a Leap hand object."""
    return hand.palm.position.y


def _palm_x(hand: Any) -> float:
    """Return palm X position from a Leap hand object."""
    return hand.palm.position.x


def _palm_z(hand: Any) -> float:
    """Return palm Z position from a Leap hand object."""
    return hand.palm.position.z


def _hand_distance(left: Any, right: Any) -> float:
    """Euclidean distance between two palms (XYZ)."""
    dx = left.palm.position.x - right.palm.position.x
    dy = left.palm.position.y - right.palm.position.y
    dz = left.palm.position.z - right.palm.position.z
    return (dx * dx + dy * dy + dz * dz) ** 0.5


def _palm_velocity_magnitude(hand: Any) -> float:
    """Rough velocity magnitude from palm position delta tracking.

    Falls back to 0.0 if no velocity data is available.
    """
    # The Leap SDK doesn't always expose velocity directly on the palm,
    # so we compute it ourselves in the engine from frame-to-frame deltas.
    return 0.0


def _thumb_finger_distance(hand: Any, digit_idx: int) -> float:
    """Euclidean distance in mm between thumb tip and another digit tip."""
    try:
        thumb_tip = hand.digits[0].bones[-1].next_joint
        finger_tip = hand.digits[digit_idx].bones[-1].next_joint
        dx = thumb_tip.x - finger_tip.x
        dy = thumb_tip.y - finger_tip.y
        dz = thumb_tip.z - finger_tip.z
        return (dx * dx + dy * dy + dz * dz) ** 0.5
    except Exception:
        return 999.0


# ======================================================================
# Gesture Engine
# ======================================================================

class GestureEngine:
    """Stateful gesture detection engine.

    Parameters
    ----------
    config : ConfigManager
        Provides all thresholds and timing values.  Expected config keys
        (under ``"gestures"``):

        - ``pinch_activate``   — pinch_strength threshold to start (0.8)
        - ``pinch_release``    — pinch_strength threshold to end   (0.4)
        - ``grab_threshold``   — grab_strength to consider "fist"  (0.85)
        - ``open_threshold``   — grab_strength below to consider "open" (0.3)
        - ``double_click_window`` — seconds between clicks (0.35)
        - ``drag_delay``       — seconds of sustained pinch before drag (0.25)
        - ``scroll_sensitivity`` — multiplier for scroll amount (3.0)
        - ``zoom_sensitivity``   — multiplier for zoom delta (1.0)
        - ``pan_sensitivity``    — multiplier for pan delta (1.0)
        - ``exit_hold_seconds``  — both-fists-still duration for exit (3.0)
        - ``exit_stillness_threshold`` — max palm movement to count as still (5.0)
    """

    # Possible modes
    MODE_CURSOR = "cursor"
    MODE_SCROLL = "scroll"
    MODE_PAN = "pan"
    MODE_ZOOM = "zoom"

    def __init__(self, config: "ConfigManager") -> None:
        self._config = config
        self._mode: str = self.MODE_CURSOR

        # --- Pinch / click state ---
        self._pinch_active: bool = False
        self._pinch_start_time: float = 0.0
        self._is_dragging: bool = False
        self._last_click_time: float = 0.0
        self._pending_click: bool = False
        self._pending_click_time: float = 0.0

        # --- Right-click state ---
        self._right_click_pinch_active: bool = False

        # --- Smoothed strength values for sturdiness ---
        self._smoothed_pinch_strength: Optional[float] = None
        self._smoothed_middle_pinch_strength: Optional[float] = None

        # --- Scroll state ---
        self._scroll_prev_y: float | None = None

        # --- Pan state ---
        self._pan_active: bool = False
        self._pan_prev_x: float | None = None
        self._pan_prev_y: float | None = None

        # --- Zoom state ---
        self._zoom_prev_distance: float | None = None

        # --- Exit gesture state ---
        self._both_fists_start: float | None = None
        self._exit_prev_left_pos: tuple[float, float, float] | None = None
        self._exit_prev_right_pos: tuple[float, float, float] | None = None

        logger.debug("GestureEngine initialised")

    # ------------------------------------------------------------------
    # Config accessors (re-read each frame so hot-reload works)
    # ------------------------------------------------------------------

    def _g(self, key: str, default: Any = None) -> Any:
        """Shorthand: read from gestures.* config."""
        return self._config.get(f"gestures.{key}", default)

    @property
    def _pinch_activate(self) -> float:
        return float(self._g("pinch_activate", 0.8))

    @property
    def _pinch_release(self) -> float:
        return float(self._g("pinch_release", 0.4))

    @property
    def _grab_threshold(self) -> float:
        return float(self._g("grab_threshold", 0.85))

    @property
    def _open_threshold(self) -> float:
        return float(self._g("open_threshold", 0.3))

    @property
    def _double_click_window(self) -> float:
        return float(self._g("double_click_window", 0.35))

    @property
    def _drag_delay(self) -> float:
        return float(self._g("drag_delay", 0.25))

    @property
    def _scroll_sensitivity(self) -> float:
        return float(self._g("scroll_sensitivity", 3.0))

    @property
    def _zoom_sensitivity(self) -> float:
        return float(self._g("zoom_sensitivity", 1.0))

    @property
    def _pan_sensitivity(self) -> float:
        return float(self._g("pan_sensitivity", 1.0))

    @property
    def _exit_hold_seconds(self) -> float:
        return float(self._g("exit_hold_seconds", 3.0))

    @property
    def _exit_stillness_threshold(self) -> float:
        return float(self._g("exit_stillness_threshold", 5.0))

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def process_frame(self, left_hand: Any | None, right_hand: Any | None) -> list[GestureEvent]:
        """Process one tracking frame and return detected gesture events.

        Parameters
        ----------
        left_hand : hand object | None
            Leap hand object for the left hand, or ``None`` if absent.
        right_hand : hand object | None
            Leap hand object for the right hand, or ``None`` if absent.

        Returns
        -------
        list[GestureEvent]
            Zero or more events detected in this frame.
        """
        events: list[GestureEvent] = []
        now = time.monotonic()

        # Determine hand states
        left_fist = self._is_fist(left_hand)
        left_open = self._is_open(left_hand)
        right_fist = self._is_fist(right_hand)
        right_open = self._is_open(right_hand)

        # --- Exit gesture (both fists held still) ---
        exit_event = self._check_exit_gesture(left_hand, right_hand, left_fist, right_fist, now)
        if exit_event:
            events.append(exit_event)
            return events  # Exit trumps everything

        # --- Mode transitions ---
        new_mode = self._determine_mode(
            left_hand, right_hand,
            left_fist, left_open,
            right_fist, right_open,
        )
        if new_mode != self._mode:
            # Clean up old mode
            events.extend(self._exit_mode(self._mode))
            old_mode = self._mode
            self._mode = new_mode
            events.append(GestureEvent(
                GestureType.MODE_CHANGE,
                {"mode_name": new_mode, "previous_mode": old_mode},
            ))
            logger.info("Mode changed: %s -> %s", old_mode, new_mode)

        # --- Process gestures in current mode ---
        if self._mode == self.MODE_CURSOR:
            events.extend(self._process_cursor_mode(left_hand, right_hand, now))
        elif self._mode == self.MODE_SCROLL:
            events.extend(self._process_scroll_mode(right_hand))
        elif self._mode == self.MODE_PAN:
            events.extend(self._process_pan_mode(left_hand, right_hand))
        elif self._mode == self.MODE_ZOOM:
            events.extend(self._process_zoom_mode(left_hand, right_hand))

        return events

    def reset(self) -> None:
        """Reset all internal state.  Call when tracking is lost."""
        was_dragging = self._is_dragging
        was_panning = self._pan_active

        self._pinch_active = False
        self._pinch_start_time = 0.0
        self._is_dragging = False
        self._last_click_time = 0.0
        self._pending_click = False
        self._pending_click_time = 0.0
        self._right_click_pinch_active = False
        self._scroll_prev_y = None
        self._pan_active = False
        self._pan_prev_x = None
        self._pan_prev_y = None
        self._zoom_prev_distance = None
        self._both_fists_start = None
        self._exit_prev_left_pos = None
        self._exit_prev_right_pos = None
        self._mode = self.MODE_CURSOR
        self._smoothed_pinch_strength = None
        self._smoothed_middle_pinch_strength = None

        if was_dragging:
            logger.debug("Reset while dragging — implicit drag end")
        if was_panning:
            logger.debug("Reset while panning — implicit pan end")

        logger.debug("GestureEngine state reset")

    def get_current_mode(self) -> str:
        """Return the current interaction mode name.

        Returns
        -------
        str
            One of ``"cursor"``, ``"scroll"``, ``"pan"``, ``"zoom"``.
        """
        return self._mode

    def reload_config(self) -> None:
        """Re-read configuration values.

        Since all thresholds are looked up dynamically from the
        ConfigManager on every frame, this is essentially a no-op.
        Provided for interface compatibility with the application
        orchestrator.
        """
        self.reset()
        logger.debug("GestureEngine config reloaded (state reset)")

    # ------------------------------------------------------------------
    # Hand classification helpers
    # ------------------------------------------------------------------

    def _is_fist(self, hand: Any | None) -> bool:
        """True if *hand* grab_strength exceeds the fist threshold."""
        if hand is None:
            return False
        return hand.grab_strength >= self._grab_threshold

    def _is_open(self, hand: Any | None) -> bool:
        """True if *hand* grab_strength is below the open threshold."""
        if hand is None:
            return False
        return hand.grab_strength <= self._open_threshold

    def _is_pinching(self, hand: Any | None) -> bool:
        """True if *hand* pinch_strength exceeds the activation threshold."""
        if hand is None:
            return False
        return hand.pinch_strength >= self._pinch_activate

    def _pinch_released(self, hand: Any | None) -> bool:
        """True if pinch_strength dropped below the release threshold (hysteresis)."""
        if hand is None:
            return True  # Hand lost = pinch released
        return hand.pinch_strength <= self._pinch_release

    # ------------------------------------------------------------------
    # Mode determination
    # ------------------------------------------------------------------

    def _determine_mode(
        self,
        left_hand: Any | None,
        right_hand: Any | None,
        left_fist: bool,
        left_open: bool,
        right_fist: bool,
        right_open: bool,
    ) -> str:
        """Determine the interaction mode based on hand poses.

        Priority order:
          1. Zoom  — both fists
          2. Scroll — left fist + right open
          3. Pan    — both hands open
          4. Cursor — default / single hand
        """
        if left_hand is not None and right_hand is not None:
            # Both hands present
            if left_fist and right_fist:
                return self.MODE_ZOOM
            if left_fist and right_open:
                return self.MODE_SCROLL
            if left_open and right_open:
                return self.MODE_PAN

        # Default: cursor mode
        return self.MODE_CURSOR

    def _exit_mode(self, mode: str) -> list[GestureEvent]:
        """Clean-up events when leaving a mode."""
        events: list[GestureEvent] = []

        if mode == self.MODE_CURSOR:
            if self._is_dragging:
                events.append(GestureEvent(GestureType.DRAG_END))
                self._is_dragging = False
                self._pinch_active = False
                logger.debug("Drag ended (mode exit)")
        elif mode == self.MODE_SCROLL:
            self._scroll_prev_y = None
        elif mode == self.MODE_PAN:
            if self._pan_active:
                events.append(GestureEvent(GestureType.PAN_END))
                self._pan_active = False
            self._pan_prev_x = None
            self._pan_prev_y = None
        elif mode == self.MODE_ZOOM:
            self._zoom_prev_distance = None

        return events

    # ------------------------------------------------------------------
    # Cursor mode: click, double-click, drag
    # ------------------------------------------------------------------

    def _update_smoothed_strengths(self, hand: Any | None) -> None:
        """Update smoothed pinch strength and middle pinch strength for the primary hand."""
        if hand is None:
            self._smoothed_pinch_strength = 0.0
            self._smoothed_middle_pinch_strength = 0.0
            return

        # 1. Index pinch strength
        raw_pinch = hand.pinch_strength
        smoothing = float(self._g("pinch_smoothing", 0.5))
        if self._smoothed_pinch_strength is None:
            self._smoothed_pinch_strength = raw_pinch
        else:
            self._smoothed_pinch_strength = (1.0 - smoothing) * raw_pinch + smoothing * self._smoothed_pinch_strength

        # 2. Middle pinch strength (calculated from thumb-middle distance)
        # Distance [20mm, 60mm] mapped to strength [1.0, 0.0]
        dist = _thumb_finger_distance(hand, 2) # 2 is middle finger
        raw_middle = 1.0 - (max(20.0, min(60.0, dist)) - 20.0) / 40.0
        
        if self._smoothed_middle_pinch_strength is None:
            self._smoothed_middle_pinch_strength = raw_middle
        else:
            self._smoothed_middle_pinch_strength = (1.0 - smoothing) * raw_middle + smoothing * self._smoothed_middle_pinch_strength

    def _process_cursor_mode(
        self,
        left_hand: Any | None,
        right_hand: Any | None,
        now: float,
    ) -> list[GestureEvent]:
        events: list[GestureEvent] = []

        # Ambidextrous assignment: if only one hand is in the air, treat it as the primary hand
        primary_hand = None
        secondary_hand = None
        if right_hand is not None:
            primary_hand = right_hand
            secondary_hand = left_hand
        elif left_hand is not None:
            primary_hand = left_hand
            secondary_hand = None

        click_mode = self._g("click_mode", "pinch")

        if primary_hand is not None:
            # Update smoothed strengths for primary hand
            self._update_smoothed_strengths(primary_hand)
            
            if click_mode == "wall":
                # Touchscreen wall clicking mode
                events.extend(self._process_wall_click(primary_hand, now))
            else:
                # Normal index-pinch left click / drag
                events.extend(self._process_primary_pinch(self._smoothed_pinch_strength or 0.0, now))

            # Right click check on primary hand (middle-finger pinch)
            right_click_finger = self._g("right_click_finger", "middle")
            if right_click_finger == "middle":
                # Primary hand middle-finger pinch triggers right click
                events.extend(self._process_primary_right_pinch(self._smoothed_middle_pinch_strength or 0.0, now))
        else:
            # Reset smoothed strengths when no hand is present
            self._smoothed_pinch_strength = None
            self._smoothed_middle_pinch_strength = None

            # Handle wall/pinch release if hand is lost
            if self._pinch_active:
                events.append(GestureEvent(GestureType.DRAG_END))
                self._is_dragging = False
                self._pinch_active = False
                logger.debug("Primary hand lost — implicit drag end")

        # --- Secondary hand pinch: right click (only when primary hand isn't pinching/dragging) ---
        # Only active if right_click_finger is configured to left_hand / secondary
        right_click_finger = self._g("right_click_finger", "middle")
        if right_click_finger == "left_hand" and secondary_hand is not None and not self._pinch_active:
            # We can use the secondary hand's index pinch strength
            raw_sec_pinch = secondary_hand.pinch_strength
            events.extend(self._process_secondary_pinch(raw_sec_pinch, now))

        # --- Flush pending single click if double-click window expired ---
        if self._pending_click and (now - self._pending_click_time) > self._double_click_window:
            events.append(GestureEvent(GestureType.LEFT_CLICK))
            self._pending_click = False
            logger.debug("Single left click emitted (double-click window expired)")

        return events

    def _process_primary_pinch(self, strength: float, now: float) -> list[GestureEvent]:
        """Handle right-hand pinch for left click and drag."""
        events: list[GestureEvent] = []

        if not self._pinch_active:
            # Check for pinch activation
            if strength >= self._pinch_activate:
                self._pinch_active = True
                self._pinch_start_time = now
                logger.debug("Pinch activated (strength=%.2f)", strength)
        else:
            # Pinch is active — check for drag or release
            if strength <= self._pinch_release:
                # --- Release ---
                if self._is_dragging:
                    events.append(GestureEvent(GestureType.DRAG_END))
                    self._is_dragging = False
                    logger.debug("Drag ended")
                else:
                    # It was a click (pinch-and-release before drag delay)
                    if self._pending_click:
                        # Second click within double-click window → double click
                        events.append(GestureEvent(GestureType.DOUBLE_CLICK))
                        self._pending_click = False
                        logger.debug("Double click emitted")
                    else:
                        # First click — defer to allow double-click detection
                        self._pending_click = True
                        self._pending_click_time = now
                        logger.debug("Click pending (waiting for potential double-click)")

                self._pinch_active = False
                self._last_click_time = now
            elif not self._is_dragging:
                # Still pinching — check if we should transition to drag
                if (now - self._pinch_start_time) >= self._drag_delay:
                    self._is_dragging = True
                    # Flush any pending click before starting drag
                    if self._pending_click:
                        events.append(GestureEvent(GestureType.LEFT_CLICK))
                        self._pending_click = False
                    events.append(GestureEvent(GestureType.DRAG_START))
                    logger.debug("Drag started")

        return events

    def _process_primary_right_pinch(self, strength: float, now: float) -> list[GestureEvent]:
        """Handle primary-hand middle finger pinch for right click."""
        events: list[GestureEvent] = []

        if not self._right_click_pinch_active:
            if strength >= self._pinch_activate:
                self._right_click_pinch_active = True
                logger.debug("Right-click middle pinch activated (strength=%.2f)", strength)
        else:
            if strength <= self._pinch_release:
                events.append(GestureEvent(GestureType.RIGHT_CLICK))
                self._right_click_pinch_active = False
                logger.debug("Right click emitted (middle pinch)")

        return events

    def _process_secondary_pinch(self, strength: float, now: float) -> list[GestureEvent]:
        """Handle secondary-hand pinch for right click."""
        events: list[GestureEvent] = []

        if not self._right_click_pinch_active:
            if strength >= self._pinch_activate:
                self._right_click_pinch_active = True
                logger.debug("Secondary hand right-click pinch activated (strength=%.2f)", strength)
        else:
            if strength <= self._pinch_release:
                events.append(GestureEvent(GestureType.RIGHT_CLICK))
                self._right_click_pinch_active = False
                logger.debug("Right click emitted (secondary hand)")

        return events

    def _process_wall_click(self, hand: Any, now: float) -> list[GestureEvent]:
        """Handle Z-axis touchscreen wall clicking."""
        events: list[GestureEvent] = []
        z_val = hand.palm.position.z
        threshold = float(self._g("wall_z_threshold", -30.0))
        hysteresis = float(self._g("wall_z_hysteresis", 15.0))

        if not self._pinch_active:
            # Check for press-in (Z goes below threshold, meaning hand goes forward closer to screen)
            if z_val <= threshold:
                self._pinch_active = True
                self._pinch_start_time = now
                self._is_dragging = True
                events.append(GestureEvent(GestureType.DRAG_START))
                logger.debug("Wall press-in activated (Z=%.2f <= threshold=%.2f)", z_val, threshold)
        else:
            # Already pressed in (dragging) — check for pull-back (Z goes above threshold + hysteresis)
            if z_val >= (threshold + hysteresis):
                events.append(GestureEvent(GestureType.DRAG_END))
                self._is_dragging = False
                self._pinch_active = False
                logger.debug("Wall pull-back released (Z=%.2f >= threshold+hysteresis=%.2f)", z_val, threshold + hysteresis)

        return events

    # ------------------------------------------------------------------
    # Scroll mode
    # ------------------------------------------------------------------

    def _process_scroll_mode(self, right_hand: Any | None) -> list[GestureEvent]:
        """Scroll mode: right hand vertical motion controls scroll."""
        events: list[GestureEvent] = []

        if right_hand is None:
            self._scroll_prev_y = None
            return events

        current_y = _palm_y(right_hand)

        if self._scroll_prev_y is not None:
            delta_y = current_y - self._scroll_prev_y
            # Only emit if there's meaningful movement
            if abs(delta_y) > 0.5:
                scroll_amount = delta_y * self._scroll_sensitivity
                events.append(GestureEvent(
                    GestureType.SCROLL,
                    {"scroll_amount": scroll_amount},
                ))

        self._scroll_prev_y = current_y
        return events

    # ------------------------------------------------------------------
    # Pan mode
    # ------------------------------------------------------------------

    def _process_pan_mode(
        self, left_hand: Any | None, right_hand: Any | None
    ) -> list[GestureEvent]:
        """Pan mode: average of both palms' motion drives panning."""
        events: list[GestureEvent] = []

        if left_hand is None or right_hand is None:
            if self._pan_active:
                events.append(GestureEvent(GestureType.PAN_END))
                self._pan_active = False
            self._pan_prev_x = None
            self._pan_prev_y = None
            return events

        avg_x = (_palm_x(left_hand) + _palm_x(right_hand)) / 2.0
        avg_y = (_palm_y(left_hand) + _palm_y(right_hand)) / 2.0

        if self._pan_prev_x is not None and self._pan_prev_y is not None:
            dx = (avg_x - self._pan_prev_x) * self._pan_sensitivity
            dy = (avg_y - self._pan_prev_y) * self._pan_sensitivity

            if abs(dx) > 0.3 or abs(dy) > 0.3:
                if not self._pan_active:
                    events.append(GestureEvent(GestureType.PAN_START))
                    self._pan_active = True
                    logger.debug("Pan started")

                events.append(GestureEvent(
                    GestureType.PAN_MOVE,
                    {"pan_delta": (dx, dy)},
                ))

        self._pan_prev_x = avg_x
        self._pan_prev_y = avg_y
        return events

    # ------------------------------------------------------------------
    # Zoom mode
    # ------------------------------------------------------------------

    def _process_zoom_mode(
        self, left_hand: Any | None, right_hand: Any | None
    ) -> list[GestureEvent]:
        """Zoom mode: distance between fists controls zoom."""
        events: list[GestureEvent] = []

        if left_hand is None or right_hand is None:
            self._zoom_prev_distance = None
            return events

        current_distance = _hand_distance(left_hand, right_hand)

        if self._zoom_prev_distance is not None:
            delta = (current_distance - self._zoom_prev_distance) * self._zoom_sensitivity
            if abs(delta) > 0.5:
                events.append(GestureEvent(
                    GestureType.ZOOM,
                    {"zoom_delta": delta},
                ))

        self._zoom_prev_distance = current_distance
        return events

    # ------------------------------------------------------------------
    # Exit gesture
    # ------------------------------------------------------------------

    def _check_exit_gesture(
        self,
        left_hand: Any | None,
        right_hand: Any | None,
        left_fist: bool,
        right_fist: bool,
        now: float,
    ) -> GestureEvent | None:
        """Detect both-fists-held-still for the exit gesture."""
        if not (left_fist and right_fist and left_hand is not None and right_hand is not None):
            self._both_fists_start = None
            self._exit_prev_left_pos = None
            self._exit_prev_right_pos = None
            return None

        lp = (left_hand.palm.position.x, left_hand.palm.position.y, left_hand.palm.position.z)
        rp = (right_hand.palm.position.x, right_hand.palm.position.y, right_hand.palm.position.z)

        if self._exit_prev_left_pos is not None and self._exit_prev_right_pos is not None:
            # Check stillness
            left_moved = sum(
                (a - b) ** 2 for a, b in zip(lp, self._exit_prev_left_pos)
            ) ** 0.5
            right_moved = sum(
                (a - b) ** 2 for a, b in zip(rp, self._exit_prev_right_pos)
            ) ** 0.5

            threshold = self._exit_stillness_threshold
            if left_moved > threshold or right_moved > threshold:
                # Movement detected — reset timer
                self._both_fists_start = now
        else:
            # First frame with both fists
            self._both_fists_start = now

        self._exit_prev_left_pos = lp
        self._exit_prev_right_pos = rp

        if self._both_fists_start is not None:
            elapsed = now - self._both_fists_start
            if elapsed >= self._exit_hold_seconds:
                logger.info("Exit gesture detected (held %.1fs)", elapsed)
                self._both_fists_start = None
                return GestureEvent(
                    GestureType.EXIT_REQUEST,
                    {"hold_duration": elapsed},
                )

        return None
