"""LeapController's main window. All Tk operations run on the GUI thread."""

from __future__ import annotations

import time
import tkinter as tk
from tkinter import ttk

from .. import __version__
from ..overlay import FIELD, paint_hands
from . import styles as S
from .calibration import CalibrationDialog
from .camera_view import paint_camera
from .settings_profiles import SettingsProfiles
from .settings_tabs import SettingsTabs


class SettingsWindow(SettingsTabs, SettingsProfiles):
    def __init__(self, root: tk.Tk, app):
        self.root = root
        self.app = app
        self.config = app.config
        self.calibrating = False
        self.camera_view = not app.preview
        self.variables: dict = {}
        self._last_status = None
        self._snapshot = None
        S.apply_theme(root)
        root.title(f"LeapController {__version__}")
        root.geometry("860x655")
        root.minsize(700, 555)
        root.protocol("WM_DELETE_WINDOW", app.close_window)
        root.bind("<Control-s>", lambda _: self.apply())

        header = ttk.Frame(root, padding=(20, 14, 20, 10))
        header.pack(fill="x")
        ttk.Label(header, text="LeapController", style="Title.TLabel").pack(side="left")
        ttk.Label(header, text=f"v{__version__}", style="Small.TLabel").pack(side="left", padx=(10, 0))
        ttk.Button(header, text="Quit", command=app.stop.set).pack(side="right")

        self.tabs = ttk.Notebook(root)
        self.tabs.pack(fill="both", expand=True, padx=20)
        self.tabs.enable_traversal()
        self._build_overview()
        self.build_pointer()
        self.build_gestures()
        self.build_preferences()
        self.build_profiles()
        self.build_help()

        footer = ttk.Frame(root, padding=(20, 10, 20, 14))
        footer.pack(fill="x")
        self.notice = tk.StringVar(value=self.config.warning)
        self.notice_label = ttk.Label(footer, textvariable=self.notice, style="Small.TLabel", wraplength=475)
        self.notice_label.pack(side="left", fill="x", expand=True)
        self.apply_button = ttk.Button(footer, text="Apply settings", style="Accent.TButton", command=self.apply)
        self.apply_button.pack(side="right", padx=(8, 0))
        ttk.Button(footer, text="Undo edits", command=self.sync_controls).pack(side="right")
        for value, _, _ in self.variables.values():
            value.trace_add("write", self._track_edit)
        self._track_edit()

    @property
    def visible(self) -> bool:
        return self.root.state() not in {"withdrawn", "iconic"}

    @property
    def wants_camera(self) -> bool:
        return self.camera_view and self.visible and self.tabs.select() == str(self.overview)

    def toggle_camera(self):
        self.camera_view = not self.camera_view
        self.camera_button.configure(text="Skeleton view" if self.camera_view else "Live camera")
        self._snapshot = None

    def show(self) -> None:
        self.root.deiconify()
        self.root.lift()

    def _build_overview(self):
        pane = ttk.Frame(self.tabs, padding=(14, 16))
        self.tabs.add(pane, text="Overview")
        self.overview = pane
        pane.columnconfigure(0, weight=5, uniform="overview")
        pane.columnconfigure(1, weight=6, uniform="overview")
        pane.rowconfigure(0, weight=1)
        state = ttk.Frame(pane, style="Panel.TFrame", padding=(16, 16))
        state.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        panel = ttk.Frame(pane, style="Panel.TFrame", padding=(14, 12))
        panel.grid(row=0, column=1, sticky="nsew")

        self.camera_label = ttk.Label(state, text="Connecting to Ultraleap", style="PanelAccent.TLabel")
        self.camera_label.pack(anchor="w")
        self.state_label = ttk.Label(state, text="Tracking paused", style="PanelTitle.TLabel")
        self.state_label.pack(anchor="w", pady=(4, 8))
        self.hint = ttk.Label(state, text="Looking for the Tracking Service.", style="PanelDetail.TLabel", wraplength=260)
        self.hint.pack(anchor="w", fill="x", pady=(0, 14))
        state.bind("<Configure>", lambda e: self.hint.configure(wraplength=max(100, e.width - 32)))
        self.tracking_button = ttk.Button(
            state, text="Resume tracking", style="Accent.TButton", command=self.app.toggle_tracking,
        )
        self.tracking_button.pack(anchor="w", pady=(0, 8))
        self.practice_button = ttk.Button(state, text="Practice with your hand", command=self.app.toggle_practice)
        if not self.app.preview:
            self.practice_button.pack(anchor="w", pady=(0, 14))
        self.telemetry = ttk.Label(state, style="Panel.TLabel")
        self.telemetry.pack(anchor="w", pady=(8, 4))
        self.profile = ttk.Label(state, style="PanelDetail.TLabel")
        self.profile.pack(anchor="w")
        guide = ttk.Frame(state, style="Panel.TFrame")
        guide.pack(fill="x", pady=(16, 4))
        for action, pose in (("Point", "Move an open hand"), ("Click", "Pinch thumb and index"), ("Drag", "Hold the pinch and move")):
            row = ttk.Frame(guide, style="Panel.TFrame")
            row.pack(fill="x", pady=3)
            ttk.Label(row, text=action, width=7, style="Panel.TLabel").pack(side="left")
            ttk.Label(row, text=pose, style="PanelDetail.TLabel").pack(side="left")
        self.shortcuts = ttk.Label(state, style="PanelDetail.TLabel", wraplength=245)
        self.shortcuts.pack(anchor="w", side="bottom", pady=(14, 2))

        title = ttk.Frame(panel, style="Panel.TFrame")
        title.pack(fill="x", pady=(0, 9))
        ttk.Label(title, text="Hand view", style="PanelTitle.TLabel").pack(side="left")
        self.camera_button = ttk.Button(title, text="Skeleton view", command=self.toggle_camera)
        self.overlay_button = ttk.Button(state, text="Hide overlay", command=self.app.toggle_overlay)
        if not self.app.preview:
            self.camera_button.pack(side="right")
            self.overlay_button.pack(side="bottom", anchor="w", pady=(4, 0))
        self.hand_view = tk.Canvas(panel, height=225, width=270, background=FIELD, highlightthickness=0)
        self.hand_view.pack(fill="both", expand=True)
        readings = ttk.Frame(panel, style="Panel.TFrame")
        readings.pack(fill="x", pady=(10, 2))
        self.palm = ttk.Label(readings, style="PanelDetail.TLabel", text="Move one hand into view")
        self.palm.pack(anchor="w", pady=(0, 5))
        self.pinch = ttk.Progressbar(readings, mode="determinate", maximum=1.0, takefocus=False, length=150)
        self.pinch.pack(side="left", fill="x", expand=True)
        ttk.Label(readings, text="Pinch strength", style="PanelDetail.TLabel").pack(side="right", padx=(10, 0))

    def pending(self) -> dict:
        items = {}
        for key, (variable, decode, _) in self.variables.items():
            value = decode(variable.get())
            if value != self.config.get(key):
                items[key] = value
        return items

    def _track_edit(self, *_):
        if hasattr(self, "apply_button"):
            self.apply_button.state(["!disabled"] if self.pending() else ["disabled"])

    def sync_controls(self):
        for key, (variable, _, encode) in self.variables.items():
            variable.set(encode(self.config.get(key)))
        self.notice_label.configure(style="Small.TLabel")
        self.notice.set("")

    def apply(self) -> bool:
        try:
            changes = self.pending()
            if changes:
                self.config.update(changes, persist=True)
                feedback = self.notice.get()
                self.sync_controls()
                if feedback.startswith("Windows sign-in registration failed"):
                    self.show_error(feedback)
                else:
                    self.notice_label.configure(style="Small.TLabel")
                    self.notice.set("Settings saved.")
            return True
        except (OSError, ValueError, tk.TclError) as exc:
            self.show_error(str(exc))
            return False

    def show_error(self, text: str) -> None:
        self.notice_label.configure(style="Warning.TLabel")
        self.notice.set(text)

    def _calibrate(self):
        if self.calibrating:
            return
        self.calibrating = True
        self.app.controller.set_enabled(False)

        def close():
            self.calibrating = False

        def save(captured):
            self.config.update({**self.pending(), **captured}, persist=True)
            self.sync_controls()
            self.notice.set("Reach saved. Use Overview to resume tracking.")

        CalibrationDialog(self.root, lambda: self.app.controller.get_status()["primary"], save, close)

    def render(self, status, snapshot: dict, hotkey_error: str) -> None:
        if not self.visible:
            return
        hands = snapshot["hands"]
        enabled = snapshot["enabled"]
        if self.app.practicing:
            title = "Practice mode" if enabled else "Practice paused"
        elif not enabled:
            title = "Tracking paused"
        elif snapshot["waiting_for_window"]:
            title = "Waiting for target window"
        else:
            title = "Tracking enabled"
        current = (status, title, snapshot["action"], len(hands), self.app.show_overlay,
                   self.config.get("profiles.active"), hotkey_error)
        if self._last_status != current:
            self._last_status = current
            self.state_label.configure(text=title)
            self.camera_label.configure(text=status.label, style=(
                "PanelAccent.TLabel" if status.state in {"ready", "preview"} else "PanelWarning.TLabel"
            ))
            tip = status.hint
            if self.app.practicing and not self.app.preview and status.state == "ready":
                tip = "Try a gesture and watch the pointer in Hand view. End practice to return to paused tracking."
            self.hint.configure(text=tip)
            control = "practice" if self.app.practicing else "tracking"
            self.tracking_button.configure(text=f"Pause {control}" if enabled else f"Resume {control}")
            self.practice_button.configure(text="End practice" if self.app.practicing else "Practice with your hand")
            self.overlay_button.configure(text="Hide overlay" if self.app.show_overlay else "Show overlay")
            rate = f" · {status.fps:.0f} Hz" if status.fps else ""
            self.telemetry.configure(text=f"{len(hands)} {'hand' if len(hands) == 1 else 'hands'} in view{rate}")
            self.profile.configure(text=f"Profile · {self.config.get('profiles.active')}")
            keys = self.config.get("keybinds")
            tracking, overlay = keys["toggle_tracking"], keys["toggle_overlay"]
            shortcuts = [
                f"{key.replace('<', '').replace('>', '').upper()}  {label}"
                for key, label in ((tracking, "Pause / resume"), (overlay, "Overlay")) if key
            ]
            self.shortcuts.configure(text=hotkey_error or ("" if self.app.preview else "\n".join(shortcuts)))
            runtime = str(status.runtime) if status.runtime else status.label
            self.diagnostics.set(
                f"{status.label} · {status.cameras} detected\n"
                f"LeapC  {runtime}\n"
                f"Settings  {self.config.config_dir}\n"
                f"Log  {self.app.log_file}"
            )

        if self.tabs.select() != str(self.overview):
            return
        pointer = None
        if snapshot["pointer"] and self.app.practicing:
            x, y = self.app.controller.mouse.position
            bounds = snapshot["bounds"]
            pointer = (min(1, max(0, (x - bounds.x) / max(1, bounds.width - 1))),
                       min(1, max(0, (y - bounds.y) / max(1, bounds.height - 1))))
        primary = snapshot["primary"]
        frame = self.app.camera_frame if self.wants_camera else None
        if frame and time.monotonic() - frame.received_at > 0.4:
            frame = None
        frame_key = frame.image.capture.key if frame else None
        last_view = (hands, enabled, pointer, snapshot["action"], frame_key, self.wants_camera,
                     self.hand_view.winfo_width(), self.hand_view.winfo_height())
        if self._snapshot == last_view:
            return
        self._snapshot = last_view
        if primary:
            p = primary.palm
            self.palm.configure(text=f"{primary.side.title()} palm  ·  X {p.x:.0f}   Y {p.y:.0f}   Z {p.z:.0f} mm")
        else:
            self.palm.configure(text="Move one hand into view")
        self.pinch.configure(value=primary.pinch if primary else 0)
        action = snapshot["action"] if enabled else "Paused"
        appearance = self.config.get("overlay")
        if frame:
            paint_camera(self.hand_view, frame, appearance, action, pointer)
        else:
            self.hand_view.camera_photo = None
            label = f"Waiting for IR   /   {action}" if self.wants_camera else action
            paint_hands(self.hand_view, hands, self.config.get("interaction_box"), appearance, label, pointer)
