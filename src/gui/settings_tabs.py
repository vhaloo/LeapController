"""Settings sections for pointer, gesture, overlay, and launch behavior."""

import tkinter as tk
from tkinter import ttk

from . import styles as S


class SettingsTabs:
    def build_pointer(self):
        tab = self._scroll_tab("Pointer")
        self._heading(tab, "Reach and response", "Calibrate from your seated position, then tune the pointer in Practice.")
        ttk.Button(tab, text="Calibrate reach…", command=self._calibrate).pack(anchor="w", pady=(0, 10))
        self._choice(tab, "Preferred hand", "cursor.preferred_hand", {"Right": "right", "Left": "left"})
        self._choice(tab, "Target display", "cursor.display", {"Primary display": "primary", "All displays": "all"})
        self._check(tab, "Keep the pointer on a display", "cursor.confined_to_screen",
                    "Useful when your displays have gaps between them.")
        self._slider(tab, "Horizontal reach", "cursor.sensitivity_x", 0.25, 5, 0.05)
        self._slider(tab, "Vertical reach", "cursor.sensitivity_y", 0.25, 5, 0.05,
                     "Use a higher value to cover more of the screen with less hand travel.")
        self._slider(tab, "Stability", "cursor.smoothing", 0, 0.98, 0.02,
                     "Higher settings steady slow movement while retaining response to fast movement.")
        self._slider(tab, "Dead zone · px", "cursor.dead_zone", 0, 60, 1)
        self._slider(tab, "Response curve", "cursor.acceleration", 0.1, 4, 0.05,
                     "1 is linear. Above 1 makes small movements around the center more sensitive.")
        self._choice(tab, "Camera orientation", "general.tracking_mode",
                     {"Desktop · facing up": "desktop", "Head-mounted": "hmd", "Screentop · facing down": "screentop"})
        self._bind_scroll_widgets(tab)

    def build_gestures(self):
        tab = self._scroll_tab("Gestures")
        self._heading(tab, "Click and hold", "Test the active settings in Practice before using them across Windows.")
        self._choice(tab, "Click style", "gestures.click_mode", {"Pinch": "pinch", "Touch plane": "wall"})
        self._choice(tab, "Right click", "gestures.right_click_finger",
                     {"Middle-finger pinch": "middle", "Other-hand pinch": "left_hand", "Off": "off"})
        self._slider(tab, "Pinch engage", "gestures.pinch_engage", 0.05, 1, 0.01)
        self._slider(tab, "Pinch release", "gestures.pinch_release", 0, 0.95, 0.01,
                     "Keep release lower than engage to avoid repeated clicks.")
        self._slider(tab, "Pinch smoothing", "gestures.pinch_smoothing", 0, 0.95, 0.05)
        self._slider(tab, "Hold before dragging · s", "gestures.drag_delay", 0.05, 2, 0.05)
        self._slider(tab, "Touch depth · mm", "gestures.wall_z_threshold", -200, 150, 1,
                     "In Touch plane mode, push through this depth to press.")
        self._slider(tab, "Touch release distance · mm", "gestures.wall_z_hysteresis", 1, 100, 1)
        self._heading(tab, "Two-hand gestures")
        self._check(tab, "Use two hands for scroll, pan and zoom", "gestures.two_hands")
        self._check(tab, "Quit when both fists stay still", "gestures.exit_enabled")
        self._slider(tab, "Time to quit · s", "gestures.exit_hold_time", 0.75, 15, 0.25)
        self._slider(tab, "Scroll speed", "gestures.scroll_sensitivity", 0.005, 0.5, 0.005)
        self._slider(tab, "Pan speed", "gestures.pan_sensitivity", 0.25, 15, 0.25)
        self._slider(tab, "Zoom speed", "gestures.zoom_sensitivity", 0.005, 0.5, 0.005)
        self._slider(tab, "Fist threshold", "gestures.grab_threshold", 0.05, 1, 0.01)
        self._slider(tab, "Open hand threshold", "gestures.open_threshold", 0, 0.95, 0.01)
        self._bind_scroll_widgets(tab)

    def build_preferences(self):
        tab = self._scroll_tab("Preferences")
        self._heading(tab, "Floating overlay")
        self._check(tab, "Show while a hand is visible", "overlay.enabled")
        self._slider(tab, "Opacity", "overlay.opacity", 0.1, 1, 0.05)
        self._slider(tab, "Size · px", "overlay.size", 100, 480, 2)
        self._choice(tab, "Position", "overlay.position", {
            "Bottom right": "bottom_right", "Bottom left": "bottom_left",
            "Top right": "top_right", "Top left": "top_left",
        })
        self._check(tab, "Show gesture name", "overlay.show_gestures")
        self._check(tab, "Show tracking confidence ring", "overlay.show_confidence")
        self._heading(tab, "Sound and startup")
        self._check(tab, "Play gesture sounds", "general.sound_feedback")
        self._check(tab, "Show tray notifications", "general.show_notifications")
        self._check(tab, "Open in the notification area", "general.start_minimized")
        self._check(tab, "Resume tracking on launch", "general.enabled")
        if not self.app.preview:
            self._check(tab, "Start with Windows", "general.start_with_windows")
        self._bind_scroll_widgets(tab)

    def _heading(self, parent, title, detail=""):
        ttk.Label(parent, text=title, style="Heading.TLabel").pack(anchor="w", pady=(5, 3))
        if detail:
            ttk.Label(parent, text=detail, style="Secondary.TLabel", wraplength=510).pack(anchor="w", pady=(0, 10))

    def _check(self, parent, label, key, description=""):
        value = tk.BooleanVar(value=self.config.get(key))
        self.variables[key] = (value, lambda x: x, lambda x: x)
        ttk.Checkbutton(parent, text=label, variable=value).pack(anchor="w", pady=3)
        if description:
            ttk.Label(parent, text=description, style="Small.TLabel", wraplength=480).pack(anchor="w", padx=22)

    def _choice(self, parent, label, key, choices):
        row = ttk.Frame(parent)
        row.pack(fill="x", pady=5)
        inverse = {value: label for label, value in choices.items()}
        value = tk.StringVar(value=inverse[self.config.get(key)])
        self.variables[key] = (value, choices.__getitem__, inverse.__getitem__)
        ttk.Label(row, text=label).pack(side="left")
        ttk.Combobox(row, values=list(choices), state="readonly", textvariable=value, width=26).pack(side="right")

    def _slider(self, parent, label, key, lo, hi, step, description=""):
        row = ttk.Frame(parent)
        row.pack(fill="x", pady=5)
        ttk.Label(row, text=label).pack(side="left")
        value = tk.DoubleVar(value=self.config.get(key))
        # Retain exact values the user never moved, including older profile values.
        self.variables[key] = (value, float, float)
        caption = ttk.Label(row, style="Value.TLabel", width=7, anchor="e")
        caption.pack(side="right")
        def format_value(*_):
            caption.configure(text=f"{value.get():.3g}")

        def set_slider(raw):
            converted = float(raw)
            adjusted = round(lo + round((converted - lo) / step) * step, 5)
            if abs(converted - adjusted) > 0.00001:
                value.set(adjusted)

        scale = ttk.Scale(row, from_=lo, to=hi, variable=value, command=set_slider, takefocus=True, length=205)
        scale.pack(side="right", padx=(12, 0))
        value.trace_add("write", format_value)
        format_value()
        if description:
            ttk.Label(parent, text=description, style="Small.TLabel", wraplength=510).pack(anchor="w", pady=(0, 3))

    def _scroll_tab(self, title):
        frame = ttk.Frame(self.tabs)
        self.tabs.add(frame, text=title)
        canvas = tk.Canvas(frame, highlightthickness=0, background=S.COLORS["bg"])
        bar = ttk.Scrollbar(frame, orient="vertical", command=canvas.yview)
        content = ttk.Frame(canvas, padding=(18, 12, 18, 16))
        viewport = canvas.create_window(0, 0, anchor="nw", window=content)
        content.bind("<Configure>", lambda _: canvas.configure(scrollregion=canvas.bbox(viewport)))
        canvas.bind("<Configure>", lambda e: canvas.itemconfigure(viewport, width=e.width))
        canvas.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        tag = f"LeapScroll{canvas}"
        canvas.bind_class(tag, "<MouseWheel>", lambda e: canvas.yview_scroll(-int(e.delta / 120), "units"))
        canvas.bindtags((tag, *canvas.bindtags()))
        content.scroll_tag = tag
        return content

    def _bind_scroll_widgets(self, frame):
        tag = frame.scroll_tag
        def visit(widget):
            widget.bindtags((tag, *widget.bindtags()))
            for child in widget.winfo_children():
                visit(child)
        visit(frame)
