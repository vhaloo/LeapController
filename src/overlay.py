"""
LeapController hand overlay.

A transparent, always-on-top, click-through tkinter window that renders
a real-time skeletal hand visualisation driven by Leap Motion tracking data.
"""

import tkinter as tk
import math
import logging
import ctypes
from typing import Optional, Any

logger = logging.getLogger(__name__)

# Win32 constants for click-through windows
GWL_EXSTYLE = -20
WS_EX_LAYERED = 0x80000
WS_EX_TRANSPARENT = 0x20

# Default visual parameters
_DEFAULT_COLORS = {
    "bg": "#0d1117",
    "hand": "#00ff88",
    "hand_dim": "#0d4f2f",
    "joint": "#00ff88",
    "bone": "#00cc6a",
    "palm": "#00ff88",
    "confidence_ring": "#00ff88",
    "text": "#f0f6fc",
    "text_muted": "#8b949e",
    "grab_bar": "#f0883e",
    "pinch_bar": "#58a6ff",
    "panel_bg": "#161b22",
}

# Finger names (index into the fingers list)
_FINGER_NAMES = ["Thumb", "Index", "Middle", "Ring", "Pinky"]

# Bone connections: each tuple is (finger_idx, joint_from, joint_to)
# Leap provides 4 joints per finger (metacarpal → tip).
# We also draw lines from palm center to each finger's base joint.
_BONE_PAIRS: list[tuple[int, int, int]] = []
for fi in range(5):
    for ji in range(3):  # joint 0→1, 1→2, 2→3
        _BONE_PAIRS.append((fi, ji, ji + 1))


class HandOverlay:
    """Transparent overlay window showing a skeletal hand visualisation.

    The window is frameless, always-on-top, and click-through on Windows.
    It renders hand bones, joints, palm position, and gesture-strength
    indicators using a tkinter Canvas.

    Intended to be run on a dedicated thread via :meth:`run`.
    """

    def __init__(self, config_manager: Any, parent_root: Any) -> None:
        """
        Args:
            config_manager: ``ConfigManager`` providing overlay settings
                (``overlay.enabled``, ``overlay.opacity``, ``overlay.color``,
                ``overlay.size``, ``overlay.position``).
            parent_root: Parent tkinter widget (e.g. tk.Tk).
        """
        self._cfg = config_manager
        self._parent = parent_root
        self._root: Optional[tk.Toplevel] = None
        self._canvas: Optional[tk.Canvas] = None
        self._visible: bool = False
        self._running: bool = False
        self._hands_data: list[dict] = []
        self._gesture_label: str = ""

        # Cached config
        self._size: int = int(self._cfg.get("overlay.size", 220))
        self._opacity: float = float(self._cfg.get("overlay.opacity", 0.85))
        self._color: str = self._cfg.get("overlay.color", "#00ff88")
        self._position: str = self._cfg.get("overlay.position", "bottom_right")

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def update_hands(self, hands_data: list[dict]) -> None:
        """Supply new hand tracking data for rendering.

        This is safe to call from any thread — the actual redraw is
        scheduled via ``root.after()``.

        Args:
            hands_data: List of hand dicts. Each dict has keys:
                ``palm``, ``fingers``, ``type``, ``grab_strength``,
                ``pinch_strength``, ``confidence``.
        """
        self._hands_data = hands_data
        if self._root and self._running:
            try:
                self._root.after(0, self._redraw)
            except Exception:
                pass  # Window might have been destroyed

    def set_gesture_label(self, label: str) -> None:
        """Set a text label shown at the top of the overlay (e.g. 'Pinch')."""
        self._gesture_label = label

    def show(self) -> None:
        """Make the overlay visible."""
        self._visible = True
        if self._root:
            try:
                self._root.after(0, self._root.deiconify)
            except Exception:
                pass

    def hide(self) -> None:
        """Hide the overlay."""
        self._visible = False
        if self._root:
            try:
                self._root.after(0, self._root.withdraw)
            except Exception:
                pass

    def toggle(self) -> None:
        """Toggle overlay visibility."""
        if self._visible:
            self.hide()
        else:
            self.show()

    def is_visible(self) -> bool:
        """Return whether the overlay is currently shown."""
        return self._visible

    def set_position(self, position: str) -> None:
        """Move the overlay to a screen corner.

        Args:
            position: One of ``"bottom_right"``, ``"bottom_left"``,
                ``"top_right"``, ``"top_left"``.
        """
        self._position = position
        if self._root and self._running:
            try:
                self._root.after(0, self._reposition)
            except Exception:
                pass

    def initialize(self) -> None:
        """Create and configure the overlay window on the main thread."""
        self._root = tk.Toplevel(self._parent)
        self._root.withdraw()  # Hidden until show() is called

        self._setup_window()
        self._setup_canvas()
        self._make_click_through()
        self._reposition()

        self._running = True

        if self._cfg.get("overlay.enabled", True):
            self.show()

    def run(self) -> None:
        """Legacy entry point. Now calls initialize()."""
        self.initialize()

    def stop(self) -> None:
        """Destroy the overlay and exit the mainloop."""
        self._running = False
        if self._root:
            try:
                self._root.after(0, self._root.destroy)
            except Exception:
                pass
            self._root = None

    def reload_config(self) -> None:
        """Re-read visual parameters from the config manager."""
        self._size = int(self._cfg.get("overlay.size", 220))
        self._opacity = float(self._cfg.get("overlay.opacity", 0.85))
        self._color = self._cfg.get("overlay.color", "#00ff88")
        self._position = self._cfg.get("overlay.position", "bottom_right")
        if self._root and self._running:
            try:
                self._root.after(0, self._apply_config)
            except Exception:
                pass

    # ------------------------------------------------------------------
    # Window setup
    # ------------------------------------------------------------------

    def _setup_window(self) -> None:
        """Configure the root window as frameless, always-on-top, transparent."""
        root = self._root
        assert root is not None

        root.title("LeapController Overlay")
        root.overrideredirect(True)  # Frameless
        root.attributes("-topmost", True)  # Always on top
        root.attributes("-alpha", self._opacity)

        # Transparent background colour (Windows compositing)
        trans_color = "#010101"
        root.configure(bg=trans_color)
        try:
            root.attributes("-transparentcolor", trans_color)
        except tk.TclError:
            logger.debug("Transparent colour not supported on this platform.")

        root.geometry(f"{self._size}x{self._size}")

    def _setup_canvas(self) -> None:
        """Create the drawing canvas."""
        trans_color = "#010101"
        self._canvas = tk.Canvas(
            self._root,
            width=self._size,
            height=self._size,
            bg=trans_color,
            highlightthickness=0,
            borderwidth=0,
        )
        self._canvas.pack(fill=tk.BOTH, expand=True)

    def _make_click_through(self) -> None:
        """Make the window click-through on Windows using win32 API."""
        try:
            hwnd = ctypes.windll.user32.GetParent(self._root.winfo_id())
            style = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
            ctypes.windll.user32.SetWindowLongW(
                hwnd, GWL_EXSTYLE, style | WS_EX_LAYERED | WS_EX_TRANSPARENT
            )
            logger.debug("Overlay set to click-through (win32).")
        except Exception:
            logger.warning(
                "Could not set click-through — overlay may intercept clicks.",
                exc_info=True,
            )

    def _reposition(self) -> None:
        """Place the overlay in the configured screen corner."""
        root = self._root
        if root is None:
            return

        root.update_idletasks()
        screen_w = root.winfo_screenwidth()
        screen_h = root.winfo_screenheight()
        margin = 16

        pos = self._position
        if pos == "top_left":
            x, y = margin, margin
        elif pos == "top_right":
            x, y = screen_w - self._size - margin, margin
        elif pos == "bottom_left":
            x, y = margin, screen_h - self._size - margin - 40  # taskbar
        else:  # bottom_right (default)
            x, y = screen_w - self._size - margin, screen_h - self._size - margin - 40

        root.geometry(f"{self._size}x{self._size}+{x}+{y}")

    def _apply_config(self) -> None:
        """Apply changed config to the live window."""
        if self._root is None:
            return
        self._root.attributes("-alpha", self._opacity)
        self._root.geometry(f"{self._size}x{self._size}")
        if self._canvas:
            self._canvas.configure(width=self._size, height=self._size)
        self._reposition()

    # ------------------------------------------------------------------
    # Drawing
    # ------------------------------------------------------------------

    def _redraw(self) -> None:
        """Clear the canvas and redraw all hands."""
        canvas = self._canvas
        if canvas is None:
            return

        canvas.delete("all")

        # Semi-transparent dark panel background
        pad = 4
        self._rounded_rect(
            canvas,
            pad,
            pad,
            self._size - pad,
            self._size - pad,
            radius=14,
            fill=_DEFAULT_COLORS["panel_bg"],
            outline=_DEFAULT_COLORS["hand_dim"],
            width=1,
        )

        if not self._hands_data:
            # No hands — show placeholder
            canvas.create_text(
                self._size // 2,
                self._size // 2,
                text="No hands\ndetected",
                fill=_DEFAULT_COLORS["text_muted"],
                font=("Segoe UI", 10),
                justify=tk.CENTER,
            )
            return

        # Gesture label
        if self._gesture_label:
            canvas.create_text(
                self._size // 2,
                18,
                text=self._gesture_label,
                fill=self._color,
                font=("Segoe UI", 9, "bold"),
                anchor=tk.CENTER,
            )

        for hand in self._hands_data:
            self._draw_hand(canvas, hand)

    def _draw_hand(self, canvas: tk.Canvas, hand: dict) -> None:
        """Render a single hand skeleton with indicators."""
        palm = hand.get("palm", {})
        fingers = hand.get("fingers", [])
        grab = hand.get("grab_strength", 0.0)
        pinch = hand.get("pinch_strength", 0.0)
        confidence = hand.get("confidence", 1.0)
        hand_type = hand.get("type", "right")

        # Map 3D palm coords to canvas coords
        # We expect normalised-ish coords; scale to canvas size
        cx = self._map_x(palm.get("x", 0.0))
        cy = self._map_y(palm.get("y", 0.0))

        # ---- Confidence ring around palm ------------------------------
        ring_r = 18
        ring_width = max(1, int(confidence * 3))
        ring_color = self._alpha_color(self._color, confidence)
        canvas.create_oval(
            cx - ring_r,
            cy - ring_r,
            cx + ring_r,
            cy + ring_r,
            outline=ring_color,
            width=ring_width,
            dash=(4, 2) if confidence < 0.5 else (),
        )

        # ---- Palm dot -------------------------------------------------
        palm_r = 6
        canvas.create_oval(
            cx - palm_r,
            cy - palm_r,
            cx + palm_r,
            cy + palm_r,
            fill=self._color,
            outline="",
        )

        # ---- Fingers / bones ------------------------------------------
        joint_positions: list[list[tuple[float, float]]] = []

        for fi, finger in enumerate(fingers):
            joints = finger.get("joints", [])
            mapped: list[tuple[float, float]] = []
            for joint in joints:
                jx = self._map_x(joint.get("x", 0.0))
                jy = self._map_y(joint.get("y", 0.0))
                mapped.append((jx, jy))
            joint_positions.append(mapped)

        # Draw bones
        for fi, ji_from, ji_to in _BONE_PAIRS:
            if fi >= len(joint_positions):
                continue
            jps = joint_positions[fi]
            if ji_from >= len(jps) or ji_to >= len(jps):
                continue
            x1, y1 = jps[ji_from]
            x2, y2 = jps[ji_to]
            canvas.create_line(
                x1, y1, x2, y2,
                fill=_DEFAULT_COLORS["bone"],
                width=2,
                capstyle=tk.ROUND,
            )

        # Lines from palm to each finger base
        for fi in range(len(joint_positions)):
            jps = joint_positions[fi]
            if jps:
                canvas.create_line(
                    cx, cy, jps[0][0], jps[0][1],
                    fill=_DEFAULT_COLORS["hand_dim"],
                    width=1,
                    dash=(2, 3),
                )

        # Draw joints
        for fi in range(len(joint_positions)):
            jps = joint_positions[fi]
            for ji, (jx, jy) in enumerate(jps):
                r = 4 if ji == len(jps) - 1 else 3  # Tip is slightly larger
                canvas.create_oval(
                    jx - r, jy - r, jx + r, jy + r,
                    fill=self._color,
                    outline="",
                )

        # ---- Strength bars --------------------------------------------
        bar_y = self._size - 36
        bar_w = self._size - 40
        bar_h = 5
        bar_x = 20

        # Pinch bar
        canvas.create_rectangle(
            bar_x, bar_y, bar_x + bar_w, bar_y + bar_h,
            fill=_DEFAULT_COLORS["panel_bg"],
            outline=_DEFAULT_COLORS["hand_dim"],
        )
        pinch_w = int(bar_w * min(pinch, 1.0))
        if pinch_w > 0:
            canvas.create_rectangle(
                bar_x, bar_y, bar_x + pinch_w, bar_y + bar_h,
                fill=_DEFAULT_COLORS["pinch_bar"],
                outline="",
            )
        canvas.create_text(
            bar_x - 2, bar_y + bar_h // 2,
            text="P",
            fill=_DEFAULT_COLORS["text_muted"],
            font=("Segoe UI", 7),
            anchor=tk.E,
        )

        # Grab bar
        bar_y2 = bar_y + bar_h + 6
        canvas.create_rectangle(
            bar_x, bar_y2, bar_x + bar_w, bar_y2 + bar_h,
            fill=_DEFAULT_COLORS["panel_bg"],
            outline=_DEFAULT_COLORS["hand_dim"],
        )
        grab_w = int(bar_w * min(grab, 1.0))
        if grab_w > 0:
            canvas.create_rectangle(
                bar_x, bar_y2, bar_x + grab_w, bar_y2 + bar_h,
                fill=_DEFAULT_COLORS["grab_bar"],
                outline="",
            )
        canvas.create_text(
            bar_x - 2, bar_y2 + bar_h // 2,
            text="G",
            fill=_DEFAULT_COLORS["text_muted"],
            font=("Segoe UI", 7),
            anchor=tk.E,
        )

        # Hand type label (L / R)
        label_char = "L" if hand_type == "left" else "R"
        canvas.create_text(
            self._size - 18,
            18,
            text=label_char,
            fill=_DEFAULT_COLORS["text_muted"],
            font=("Segoe UI", 9, "bold"),
        )

    # ------------------------------------------------------------------
    # Coordinate mapping
    # ------------------------------------------------------------------

    def _map_x(self, x: float) -> float:
        """Map a normalised X coordinate (roughly -1..1) to canvas pixels."""
        margin = 30
        usable = self._size - 2 * margin
        return margin + (x + 1.0) * 0.5 * usable

    def _map_y(self, y: float) -> float:
        """Map a normalised Y coordinate (roughly -1..1) to canvas pixels.

        Y is inverted (higher values = higher hand = lower on screen in
        many Leap SDK conventions), so we flip it.
        """
        margin = 30
        usable = self._size - 2 * margin
        return margin + (1.0 - (y + 1.0) * 0.5) * usable

    # ------------------------------------------------------------------
    # Drawing helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _rounded_rect(
        canvas: tk.Canvas,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        radius: int = 10,
        **kwargs,
    ) -> int:
        """Draw a rounded rectangle on *canvas*."""
        r = radius
        points = [
            x1 + r, y1,
            x2 - r, y1,
            x2, y1,
            x2, y1 + r,
            x2, y2 - r,
            x2, y2,
            x2 - r, y2,
            x1 + r, y2,
            x1, y2,
            x1, y2 - r,
            x1, y1 + r,
            x1, y1,
            x1 + r, y1,
        ]
        return canvas.create_polygon(points, smooth=True, **kwargs)

    @staticmethod
    def _alpha_color(hex_color: str, alpha: float) -> str:
        """Approximate transparency by blending *hex_color* toward black.

        Tkinter doesn't support per-item alpha, so we darken instead.
        """
        hex_color = hex_color.lstrip("#")
        r = int(hex_color[0:2], 16)
        g = int(hex_color[2:4], 16)
        b = int(hex_color[4:6], 16)
        alpha = max(0.0, min(1.0, alpha))
        r = int(r * alpha)
        g = int(g * alpha)
        b = int(b * alpha)
        return f"#{r:02x}{g:02x}{b:02x}"
