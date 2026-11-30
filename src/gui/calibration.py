"""Capture a comfortable control area from two hand positions."""

import statistics
import time
import tkinter as tk
from tkinter import ttk

from ..tracking import Point
from . import styles as S


def reach_from_points(lower: Point, upper: Point) -> dict[str, float]:
    if upper.x - lower.x < 60 or upper.y - lower.y < 45:
        raise ValueError("Move farther right and higher for the upper-right corner.")
    return {
        "interaction_box.x_min": round(lower.x, 1), "interaction_box.x_max": round(upper.x, 1),
        "interaction_box.y_min": round(lower.y, 1), "interaction_box.y_max": round(upper.y, 1),
        "cursor.sensitivity_x": 1.0, "cursor.sensitivity_y": 1.0,
    }


class CalibrationDialog:
    def __init__(self, parent, current_hand, on_save, on_close):
        self.current_hand = current_hand
        self.on_save = on_save
        self.on_close = on_close
        self.lower: Point | None = None
        self.samples: list[Point] = []
        self.hand_id: int | None = None
        self.deadline = 0.0
        self.timer = None
        self.window = tk.Toplevel(parent)
        self.window.title("Calibrate reach")
        self.window.configure(background=S.COLORS["bg"])
        self.window.transient(parent)
        self.window.resizable(False, False)
        self.window.protocol("WM_DELETE_WINDOW", self.close)
        self.window.bind("<Escape>", lambda _: self.close())
        body = ttk.Frame(self.window, padding=20)
        body.pack(fill="both", expand=True)
        ttk.Label(body, text="Calibrate your reach", style="Heading.TLabel").pack(anchor="w")
        ttk.Label(
            body, text="Pointer input is paused. Use one open hand and keep your arm relaxed.",
            style="Secondary.TLabel", wraplength=365,
        ).pack(anchor="w", pady=(4, 14))
        self.prompt = tk.StringVar(value="First, hold your hand at a comfortable lower-left position.")
        ttk.Label(body, textvariable=self.prompt, wraplength=365).pack(anchor="w", pady=(0, 10))
        self.position = tk.StringVar()
        ttk.Label(body, textvariable=self.position, style="Value.TLabel").pack(anchor="w", pady=(0, 14))
        buttons = ttk.Frame(body)
        buttons.pack(fill="x")
        ttk.Button(buttons, text="Cancel", command=self.close).pack(side="right")
        self.capture = ttk.Button(buttons, text="Capture lower left", style="Accent.TButton", command=self.start)
        self.capture.pack(side="left")
        self.window.grab_set()
        self.capture.focus_set()
        self.tick()

    def start(self):
        self.capture.state(["disabled"])
        self.samples.clear()
        self.hand_id = None
        self.deadline = time.monotonic() + 2.5

    def tick(self):
        hand = self.current_hand()
        display = f"X {hand.palm.x:.0f}  Y {hand.palm.y:.0f} mm" if hand else "Waiting for a hand"
        self.position.set(display)
        if self.deadline:
            remaining = self.deadline - time.monotonic()
            if remaining > 0.5:
                self.prompt.set(f"Hold the position. Sampling in {remaining - 0.5:.1f} s.")
            elif remaining > 0:
                self.prompt.set("Sampling…")
                if hand:
                    if self.hand_id != hand.id:
                        self.samples.clear()
                        self.hand_id = hand.id
                    self.samples.append(hand.palm)
            else:
                self.deadline = 0
                if self.finish_capture():
                    return
        self.timer = self.window.after(50, self.tick)

    def finish_capture(self) -> bool:
        self.capture.state(["!disabled"])
        if len(self.samples) < 5:
            self.prompt.set("Keep one hand visible throughout the capture and try again.")
            return False
        point = Point(*(statistics.median(axis) for axis in zip(*self.samples)))
        if self.lower is None:
            self.lower = point
            self.capture.configure(text="Capture upper right")
            self.prompt.set("Now move up and right within a comfortable reach.")
            return False
        try:
            self.on_save(reach_from_points(self.lower, point))
        except (OSError, ValueError) as exc:
            self.prompt.set(str(exc))
            return False
        self.close()
        return True

    def close(self):
        if self.timer is not None:
            self.window.after_cancel(self.timer)
        self.window.destroy()
        self.on_close()
