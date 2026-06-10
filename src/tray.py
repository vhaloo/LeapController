"""
LeapController system tray integration.

Uses *pystray* to provide a persistent system-tray icon with a context
menu for toggling tracking, opening settings, toggling the overlay,
and quitting.  The icon is generated programmatically with Pillow —
a stylised hand silhouette on a dark circle.
"""

import logging
import math
from typing import Callable, Optional

from PIL import Image, ImageDraw, ImageFont
import pystray
from pystray import MenuItem, Menu

logger = logging.getLogger(__name__)

# Icon dimensions
_ICON_SIZE = 64
_BG_ENABLED = "#161b22"
_BG_DISABLED = "#161b22"
_HAND_ENABLED = "#00ff88"
_HAND_DISABLED = "#484f58"
_CIRCLE_BORDER_ENABLED = "#00ff88"
_CIRCLE_BORDER_DISABLED = "#30363d"


class TrayManager:
    """System-tray icon manager for LeapController.

    Manages a *pystray* icon with a context menu, status-dependent
    icon generation, and desktop notifications.

    Args:
        callbacks: Dictionary of callback functions:
            - ``toggle_enabled`` – toggle hand tracking on/off.
            - ``open_settings`` – open the settings window.
            - ``toggle_overlay`` – show/hide the hand overlay.
            - ``quit`` – clean shutdown.
    """

    def __init__(self, callbacks: dict[str, Callable]) -> None:
        self._callbacks = callbacks
        self._enabled: bool = True
        self._overlay_visible: bool = True

        self._icon: Optional[pystray.Icon] = None
        self._build_icon()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def run(self) -> None:
        """Start the tray icon.  **Blocks the calling thread.**"""
        if self._icon is None:
            self._build_icon()
        logger.info("Starting system tray icon.")
        self._icon.run()

    def update_icon(self, enabled: bool) -> None:
        """Regenerate the icon image to reflect *enabled* state.

        Args:
            enabled: Whether tracking is currently active.
        """
        self._enabled = enabled
        if self._icon:
            self._icon.icon = self._generate_icon(enabled)
            logger.debug("Tray icon updated: enabled=%s", enabled)

    def update_menu(self, enabled: bool, overlay_visible: bool) -> None:
        """Rebuild the context menu with current toggle states.

        Args:
            enabled: Whether tracking is active.
            overlay_visible: Whether the overlay is shown.
        """
        self._enabled = enabled
        self._overlay_visible = overlay_visible
        if self._icon:
            self._icon.menu = self._build_menu()
            self._icon.icon = self._generate_icon(enabled)
            self._icon.update_menu()

    def show_notification(self, title: str, message: str) -> None:
        """Display a system notification balloon.

        Args:
            title: Notification title.
            message: Notification body text.
        """
        if self._icon:
            try:
                self._icon.notify(message, title=title)
            except Exception:
                logger.warning("Failed to show notification.", exc_info=True)

    def stop(self) -> None:
        """Stop the tray icon and exit its run loop."""
        if self._icon:
            try:
                self._icon.stop()
            except Exception:
                pass
            self._icon = None
            logger.info("System tray icon stopped.")

    # ------------------------------------------------------------------
    # Icon generation (Pillow)
    # ------------------------------------------------------------------

    @staticmethod
    def _generate_icon(enabled: bool) -> Image.Image:
        """Render a 64×64 tray icon with a stylised hand silhouette.

        Args:
            enabled: ``True`` for green hand, ``False`` for grey.

        Returns:
            A Pillow ``Image`` suitable for *pystray*.
        """
        size = _ICON_SIZE
        img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        hand_color = _HAND_ENABLED if enabled else _HAND_DISABLED
        border_color = _CIRCLE_BORDER_ENABLED if enabled else _CIRCLE_BORDER_DISABLED
        bg_color = _BG_ENABLED if enabled else _BG_DISABLED

        # Background circle
        margin = 2
        draw.ellipse(
            [margin, margin, size - margin, size - margin],
            fill=bg_color,
            outline=border_color,
            width=2,
        )

        # Hand silhouette — open palm with 5 fingers
        # All coordinates are relative to the 64×64 canvas.
        cx, cy = 32, 38  # Palm centre (slightly below icon centre)
        palm_rx, palm_ry = 11, 10  # Palm ellipse radii

        # Draw palm ellipse
        draw.ellipse(
            [cx - palm_rx, cy - palm_ry, cx + palm_rx, cy + palm_ry],
            fill=hand_color,
        )

        # Finger parameters: (angle_degrees, length, width)
        # Angles measured from 12 o'clock, clockwise
        fingers = [
            (-42, 20, 5),   # Thumb  — angled outward
            (-20, 22, 4.5), # Index
            (0, 24, 4.5),   # Middle — tallest
            (16, 21, 4.5),  # Ring
            (32, 17, 4),    # Pinky  — shortest
        ]

        # Base positions along the top of the palm ellipse
        # Distribute finger bases along the top arc
        base_angles_deg = [-40, -18, 2, 20, 36]

        for (f_angle, f_len, f_width), base_deg in zip(fingers, base_angles_deg):
            # Base point on the palm ellipse
            ba = math.radians(base_deg - 90)  # -90 so 0° = top
            bx = cx + palm_rx * 0.85 * math.cos(ba)
            by = cy + palm_ry * 0.85 * math.sin(ba)

            # Tip point
            fa = math.radians(f_angle - 90)
            tx = bx + f_len * math.cos(fa)
            ty = by + f_len * math.sin(fa)

            # Draw finger as a thick line with rounded caps
            draw.line(
                [(bx, by), (tx, ty)],
                fill=hand_color,
                width=int(f_width),
            )
            # Round tip
            r = f_width / 2
            draw.ellipse([tx - r, ty - r, tx + r, ty + r], fill=hand_color)

        # Wrist
        wrist_w = 9
        draw.rectangle(
            [cx - wrist_w, cy + palm_ry - 2, cx + wrist_w, cy + palm_ry + 7],
            fill=hand_color,
        )

        return img

    # ------------------------------------------------------------------
    # Menu construction
    # ------------------------------------------------------------------

    def _build_menu(self) -> Menu:
        """Build the pystray context menu."""
        enabled = self._enabled
        overlay = self._overlay_visible

        return Menu(
            MenuItem(
                "✓  Tracking Enabled" if enabled else "✗  Tracking Disabled",
                self._on_toggle_enabled,
                default=True,
            ),
            Menu.SEPARATOR,
            MenuItem(
                "Hide Overlay" if overlay else "Show Overlay",
                self._on_toggle_overlay,
            ),
            MenuItem("Settings…", self._on_open_settings),
            Menu.SEPARATOR,
            MenuItem("Quit LeapController", self._on_quit),
        )

    def _build_icon(self) -> None:
        """Create the pystray Icon object."""
        self._icon = pystray.Icon(
            name="LeapController",
            icon=self._generate_icon(self._enabled),
            title="LeapController",
            menu=self._build_menu(),
        )

    # ------------------------------------------------------------------
    # Menu callbacks (adapt to the caller's callback dict)
    # ------------------------------------------------------------------

    def _on_toggle_enabled(self, _icon=None, _item=None) -> None:
        cb = self._callbacks.get("toggle_enabled")
        if cb:
            try:
                cb()
            except Exception:
                logger.error("toggle_enabled callback failed.", exc_info=True)

    def _on_open_settings(self, _icon=None, _item=None) -> None:
        cb = self._callbacks.get("open_settings")
        if cb:
            try:
                cb()
            except Exception:
                logger.error("open_settings callback failed.", exc_info=True)

    def _on_toggle_overlay(self, _icon=None, _item=None) -> None:
        cb = self._callbacks.get("toggle_overlay")
        if cb:
            try:
                cb()
            except Exception:
                logger.error("toggle_overlay callback failed.", exc_info=True)

    def _on_quit(self, _icon=None, _item=None) -> None:
        cb = self._callbacks.get("quit")
        if cb:
            try:
                cb()
            except Exception:
                logger.error("quit callback failed.", exc_info=True)
        self.stop()
