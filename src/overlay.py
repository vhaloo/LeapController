"""A click-through overlay and the shared hand visualization."""

from __future__ import annotations

import ctypes
import math
import tkinter as tk
from ctypes import wintypes

from .config_manager import ConfigManager
from .tracking import Hand, Point

FIELD = "#0e1920"
LINE = "#263d46"
MUTED = "#9fb5bf"
ACCENT = "#69e0c5"
LEFT = "#88b9ff"


def paint_hands(
    canvas: tk.Canvas, hands: tuple[Hand, ...], box: dict, appearance: dict,
    label: str, pointer: tuple[float, float] | None = None,
) -> None:
    canvas.delete("all")
    width, height = max(4, canvas.winfo_width()), max(4, canvas.winfo_height())
    margin = 12
    top = 30
    bottom = height - 12
    for step in range(1, 4):
        x = margin + (width - 2 * margin) * step / 4
        y = top + (bottom - top) * step / 4
        canvas.create_line(x, top, x, bottom, fill=LINE)
        canvas.create_line(margin, y, width - margin, y, fill=LINE)
    canvas.create_rectangle(margin, top, width - margin, bottom, outline=LINE)
    canvas.create_text(margin, 14, text=label, fill=MUTED, anchor="w", font=("Segoe UI", 9, "bold"))
    if not hands:
        canvas.create_text(width / 2, (top + bottom) / 2, text="No hands in view",
                           fill=MUTED, font=("Segoe UI", 10))
        return

    # Reserve a margin beyond the palm's control area for finger extension.
    x_min, x_max = box["x_min"] - 32, box["x_max"] + 32
    y_min, y_max = box["y_min"] - 25, box["y_max"] + 78
    scale = min((width - 2 * margin) / (x_max - x_min), (bottom - top) / (y_max - y_min))
    center_x, center_y = (x_max + x_min) / 2, (y_max + y_min) / 2

    def project(point: Point) -> tuple[float, float]:
        return (width / 2 + (point.x - center_x) * scale,
                (top + bottom) / 2 - (point.y - center_y) * scale)

    for hand in hands:
        x, y = project(hand.palm)
        color = LEFT if hand.side == "left" else appearance["hand_color"]
        canvas.create_oval(x - 5, y - 5, x + 5, y + 5, fill=color, outline="")
        if appearance["show_confidence"] and math.isfinite(hand.confidence):
            radius = 9 + 4 * min(1, max(0, hand.confidence))
            canvas.create_oval(x - radius, y - radius, x + radius, y + radius, outline=color, dash=(2, 3))
        for finger in hand.fingers:
            points = [project(point) for point in finger if all(map(math.isfinite, point))]
            if len(points) < 2:
                continue
            canvas.create_line(x, y, *points[0], fill=appearance["bone_color"], width=2)
            canvas.create_line(*(coordinate for p in points for coordinate in p), fill=color, width=2)
            for jx, jy in points:
                canvas.create_oval(jx - 2, jy - 2, jx + 2, jy + 2, fill=appearance["joint_color"], outline="")
    if pointer:
        x = margin + pointer[0] * (width - 2 * margin)
        y = top + pointer[1] * (bottom - top)
        canvas.create_oval(x - 5, y - 5, x + 5, y + 5, outline="#ffffff", width=2)


class HandOverlay:
    def __init__(self, root: tk.Tk, config: ConfigManager):
        self.config = config
        self.window = tk.Toplevel(root)
        self.window.withdraw()
        self.window.title("LeapController Hand Overlay")
        self.window.overrideredirect(True)
        self.window.attributes("-topmost", True)
        self.canvas = tk.Canvas(self.window, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.visible = False
        self.window.update_idletasks()
        user32 = ctypes.windll.user32
        user32.GetAncestor.argtypes = (wintypes.HWND, wintypes.UINT)
        user32.GetAncestor.restype = wintypes.HWND
        user32.GetWindowLongW.argtypes = (wintypes.HWND, ctypes.c_int)
        user32.SetWindowLongW.argtypes = (wintypes.HWND, ctypes.c_int, ctypes.c_long)
        self._hwnd = user32.GetAncestor(self.window.winfo_id(), 2)
        self._make_click_through()
        self.configure()

    def _make_click_through(self) -> None:
        user32 = ctypes.windll.user32
        style = user32.GetWindowLongW(self._hwnd, -20)
        user32.SetWindowLongW(self._hwnd, -20, style | 0x80000 | 0x20 | 0x08000000 | 0x80)

    def configure(self) -> None:
        appearance = self.config.get("overlay")
        size = int(appearance["size"])
        from .utils import display_rects

        primary = display_rects()[0]
        position = appearance["position"]
        x = 16 if position.endswith("left") else max(16, primary.width - size - 16)
        y = 16 if position.startswith("top") else max(16, primary.height - size - 64)
        self.window.geometry(f"{size}x{size}+{x}+{y}")
        self.window.attributes("-alpha", appearance["opacity"])
        self.canvas.configure(background=appearance["background_color"])

    def render(self, enabled: bool, hands: tuple[Hand, ...], label: str) -> None:
        visible = bool(enabled and hands)
        if visible != self.visible:
            self.visible = visible
            if visible:
                self.window.deiconify()
                self._hwnd = ctypes.windll.user32.GetAncestor(self.window.winfo_id(), 2)
                self._make_click_through()
            else:
                self.window.withdraw()
        if self.visible:
            appearance = self.config.get("overlay")
            paint_hands(self.canvas, hands, self.config.get("interaction_box"), appearance,
                        label if appearance["show_gestures"] else "Hand tracking")
