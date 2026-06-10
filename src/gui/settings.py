"""
Settings window for LeapController.

A tabbed configuration GUI built with tkinter + ttk, featuring a dark
theme with neon accents and live-updating slider labels.

Tabs: General | Cursor | Gestures | Overlay | Profiles | About
"""

from __future__ import annotations

import logging
import platform
import sys
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from typing import TYPE_CHECKING, Callable, Optional

from . import styles as S

if TYPE_CHECKING:
    from ..config_manager import ConfigManager
    from ..profiles import ProfileManager

logger = logging.getLogger(__name__)


class SettingsWindow:
    """Tabbed settings window (``tkinter.Toplevel``)."""

    def __init__(
        self,
        parent_root: tk.Tk,
        config_manager: ConfigManager,
        profile_manager: ProfileManager,
        on_save_callback: Optional[Callable] = None,
    ) -> None:
        self._parent = parent_root
        self._cfg = config_manager
        self._profiles = profile_manager
        self._on_save = on_save_callback
        self._win: Optional[tk.Toplevel] = None
        self._vars: dict[str, tk.Variable] = {}

    # ------------------------------------------------------------------
    # Public
    # ------------------------------------------------------------------

    def show(self) -> None:
        """Show the settings window, creating it if necessary."""
        if self._win is not None:
            try:
                self._win.deiconify()
                self._win.lift()
                self._win.focus_force()
                return
            except tk.TclError:
                self._win = None

        self._build()

    def hide(self) -> None:
        """Hide the settings window."""
        if self._win:
            self._win.withdraw()

    # ------------------------------------------------------------------
    # Build
    # ------------------------------------------------------------------

    def _build(self) -> None:
        win = tk.Toplevel(self._parent)
        win.title("LeapController Settings")
        win.geometry("620x580")
        win.minsize(520, 480)
        win.configure(bg=S.COLORS["bg_dark"])
        win.protocol("WM_DELETE_WINDOW", self.hide)
        self._win = win

        S.apply_dark_theme(win)

        # Notebook
        nb = ttk.Notebook(win)
        nb.pack(fill="both", expand=True, padx=10, pady=(10, 0))

        self._build_general_tab(nb)
        self._build_cursor_tab(nb)
        self._build_gestures_tab(nb)
        self._build_overlay_tab(nb)
        self._build_profiles_tab(nb)
        self._build_controls_tab(nb)
        self._build_logs_tab(nb)
        self._build_about_tab(nb)

        # Bottom buttons
        btn_frame = tk.Frame(win, bg=S.COLORS["bg_dark"])
        btn_frame.pack(fill="x", padx=10, pady=10)

        S.create_styled_button(btn_frame, "Apply", self._apply_settings, "accent").pack(
            side="right", padx=(5, 0)
        )
        S.create_styled_button(btn_frame, "Reset Defaults", self._reset_defaults, "warning").pack(
            side="right", padx=(5, 0)
        )
        S.create_styled_button(btn_frame, "Close", self.hide).pack(
            side="right"
        )

        win.lift()
        win.focus_force()

    # -- General -------------------------------------------------------

    def _build_general_tab(self, nb: ttk.Notebook) -> None:
        frame = self._create_scrollable_frame(nb, "General")

        self._add_toggle(
            frame, "Enable Tracking", "general.enabled",
            "Toggle all Leap Motion hand tracking and cursor control on/off."
        )
        self._add_toggle(
            frame, "Start Minimized to Tray", "general.start_minimized",
            "Start LeapController silently in the system tray without showing the settings window."
        )
        self._add_toggle(
            frame, "Sound Feedback", "general.sound_feedback",
            "Play subtle audio beeps when clicks and gestures are detected."
        )
        self._add_toggle(
            frame, "Show Notifications", "general.show_notifications",
            "Show system notifications for connection status and mode changes."
        )

    # -- Cursor --------------------------------------------------------

    def _build_cursor_tab(self, nb: ttk.Notebook) -> None:
        frame = self._create_scrollable_frame(nb, "Cursor")

        self._add_slider(
            frame, "Horizontal Sensitivity (X)", "cursor.sensitivity_x", 0.5, 5.0, 0.1,
            "Adjusts how fast the cursor moves horizontally relative to your hand."
        )
        self._add_slider(
            frame, "Vertical Sensitivity (Y)", "cursor.sensitivity_y", 0.5, 5.0, 0.1,
            "Adjusts how fast the cursor moves vertically relative to your hand."
        )
        
        # Auto-adjust button
        btn_frame = ttk.Frame(frame)
        btn_frame.pack(fill="x", pady=(4, 12))
        S.create_styled_button(
            btn_frame, 
            "Auto-Adjust Sensitivity (Resolution Based)", 
            self._auto_adjust_sensitivity,
            style="accent"
        ).pack(fill="x")

        self._add_slider(
            frame, "Smoothing", "cursor.smoothing", 0.0, 0.9, 0.05,
            "Smooths out hand tremors. Higher values make movement steadier but introduce slight lag."
        )
        self._add_slider(
            frame, "Dead Zone (px)", "cursor.dead_zone", 0, 20, 1,
            "Ignores very small hand movements to keep the cursor perfectly still when hovering."
        )
        self._add_slider(
            frame, "Acceleration", "cursor.acceleration", 0.5, 3.0, 0.1,
            "Speeds up cursor movement when you move your hand quickly, making long distance moves easier."
        )

    # -- Gestures ------------------------------------------------------

    def _build_gestures_tab(self, nb: ttk.Notebook) -> None:
        frame = self._create_scrollable_frame(nb, "Gestures")

        self._add_dropdown(
            frame, "Click Mode", "gestures.click_mode", ["pinch", "wall"],
            "Pinch: Left-click by pinching index and thumb. Wall: Push your hand forward like a touchscreen."
        )
        self._add_dropdown(
            frame, "Right Click Trigger", "gestures.right_click_finger", ["middle", "left_hand"],
            "Middle: Pinch middle finger and thumb on active hand. Left Hand: Pinch index and thumb on your other hand."
        )
        self._add_slider(
            frame, "Pinch Engage Strength", "gestures.pinch_engage", 0.3, 1.0, 0.05,
            "Pinch strength (0 to 1) required to start a click or drag gesture."
        )
        self._add_slider(
            frame, "Pinch Release Strength", "gestures.pinch_release", 0.1, 0.7, 0.05,
            "Pinch strength below which a click or drag is released. Hysteresis prevents accidental releases."
        )
        self._add_slider(
            frame, "Pinch Smoothing", "gestures.pinch_smoothing", 0.0, 0.9, 0.05,
            "Smooths pinch strength values to prevent jittery click/release triggers."
        )
        self._add_slider(
            frame, "Grab Threshold", "gestures.grab_threshold", 0.5, 1.0, 0.05,
            "Hand closure strength required to detect a fist for scroll/zoom gestures."
        )
        self._add_slider(
            frame, "Drag Delay (s)", "gestures.drag_delay", 0.05, 0.5, 0.01,
            "How long you must hold a pinch/touch to turn a click into a click-and-drag."
        )
        self._add_slider(
            frame, "Double-Click Window (s)", "gestures.double_click_window", 0.2, 0.8, 0.05,
            "Maximum time separation allowed between two pinches to register a double-click."
        )
        self._add_slider(
            frame, "Scroll Sensitivity", "gestures.scroll_sensitivity", 0.5, 5.0, 0.1,
            "Multiplier for scroll speed when moving your hand in scroll mode."
        )
        self._add_slider(
            frame, "Zoom Sensitivity", "gestures.zoom_sensitivity", 0.2, 3.0, 0.1,
            "Multiplier for zoom speed when spreading/closing fists in zoom mode."
        )
        self._add_slider(
            frame, "Wall Touch Z Threshold (mm)", "gestures.wall_z_threshold", -100.0, 50.0, 5.0,
            "Forward depth threshold (Z-axis in mm) to trigger a touch click in Wall mode. More negative is further forward."
        )
        self._add_slider(
            frame, "Wall Touch Release Hysteresis (mm)", "gestures.wall_z_hysteresis", 5.0, 50.0, 1.0,
            "Distance (in mm) you must pull your hand back to release a touchscreen touch click."
        )

    # -- Overlay -------------------------------------------------------

    def _build_overlay_tab(self, nb: ttk.Notebook) -> None:
        frame = self._create_scrollable_frame(nb, "Overlay")

        self._add_toggle(
            frame, "Show Overlay", "overlay.enabled",
            "Display a semi-transparent floating window showing real-time 3D hand tracking data."
        )
        self._add_slider(
            frame, "Opacity", "overlay.opacity", 0.1, 1.0, 0.05,
            "Sets transparency level of the floating hand overlay window."
        )
        self._add_slider(
            frame, "Size (px)", "overlay.size", 100, 400, 10,
            "Sets the width and height of the hand overlay window in pixels."
        )
        self._add_toggle(
            frame, "Show Confidence Ring", "overlay.show_confidence",
            "Draws a circular indicator representing the Leap Motion tracking confidence."
        )
        self._add_toggle(
            frame, "Show Gesture Label", "overlay.show_gestures",
            "Displays the name of the active gesture or mode in the overlay."
        )
        self._add_dropdown(
            frame, "Position", "overlay.position", ["bottom_right", "bottom_left", "top_right", "top_left"],
            "Which corner of the screen the hand overlay should snap to."
        )
        self._add_dropdown(
            frame, "Hand Color Theme", "overlay.hand_color", ["#00ff88", "#58a6ff", "#f0883e", "#f85149", "#d2a8ff", "#ffffff"],
            "Color theme of the tracked hand bone and joint visualization."
        )

    # -- Profiles ------------------------------------------------------

    def _build_profiles_tab(self, nb: ttk.Notebook) -> None:
        frame = ttk.Frame(nb, padding=15)
        nb.add(frame, text="Profiles")

        # Profile list
        ttk.Label(frame, text="Saved Profiles", font=S.FONTS["subheading"]).pack(anchor="w")

        list_frame = tk.Frame(frame, bg=S.COLORS["bg_medium"])
        list_frame.pack(fill="both", expand=True, pady=(5, 10))

        self._profile_listbox = tk.Listbox(
            list_frame,
            bg=S.COLORS["bg_input"],
            fg=S.COLORS["text_primary"],
            selectbackground=S.COLORS["accent_dim"],
            selectforeground=S.COLORS["accent"],
            font=S.FONTS["body"],
            relief="flat",
            borderwidth=1,
            highlightthickness=1,
            highlightcolor=S.COLORS["border_focus"],
            highlightbackground=S.COLORS["border"],
        )
        self._profile_listbox.pack(fill="both", expand=True, padx=2, pady=2)
        self._refresh_profile_list()

        # Buttons
        btn_row = tk.Frame(frame, bg=S.COLORS["bg_dark"])
        btn_row.pack(fill="x")

        for text, cmd in [
            ("Save Current", self._save_profile),
            ("Load", self._load_profile),
            ("Delete", self._delete_profile),
            ("Import", self._import_profile),
            ("Export", self._export_profile),
        ]:
            S.create_styled_button(btn_row, text, cmd).pack(side="left", padx=(0, 5), pady=2)

    # -- Controls ------------------------------------------------------

    def _build_controls_tab(self, nb: ttk.Notebook) -> None:
        frame = ttk.Frame(nb, padding=15)
        nb.add(frame, text="Controls")

        ttk.Label(frame, text="How to control LeapController:", font=("Segoe UI", 12, "bold")).pack(anchor="w", pady=(0, 10))

        # Instructions list
        instructions = (
            "Right Hand Only:\n"
            "  • Move open hand       → Move cursor\n"
            "  • Quick pinch          → Left click\n"
            "  • Double pinch         → Double click\n"
            "  • Pinch and hold       → Click & Drag\n"
            "  • Middle-finger pinch  → Right click\n\n"
            "Two-Hand Gestures:\n"
            "  • Left fist + Right open → Scroll vertically (move right hand)\n"
            "  • Both hands open      → Pan in any direction\n"
            "  • Both fists           → Zoom (spread / bring together)\n"
            "  • Both fists (hold 2s) → Quit application\n\n"
            "Global Hotkeys:\n"
            "  • Ctrl + Alt + L       → Toggle tracking on/off\n"
            "  • Ctrl + Alt + O       → Toggle hand overlay on/off"
        )

        txt = tk.Text(
            frame,
            bg=S.COLORS["bg_dark"],
            fg=S.COLORS["text_primary"],
            font=("Segoe UI", 10),
            relief="flat",
            borderwidth=0,
            highlightthickness=0,
        )
        txt.insert("1.0", instructions)
        txt.config(state="disabled")
        txt.pack(fill="both", expand=True)

    # -- About ---------------------------------------------------------

    def _build_about_tab(self, nb: ttk.Notebook) -> None:
        frame = ttk.Frame(nb, padding=20)
        nb.add(frame, text="About")

        ttk.Label(frame, text="LeapController", font=("Segoe UI", 20, "bold")).pack(pady=(0, 5))
        ttk.Label(frame, text="v0.0.2", font=S.FONTS["body"]).pack()
        ttk.Label(frame, text="Gesture-Based Mouse Controller", font=S.FONTS["body"]).pack(pady=(5, 15))

        sep = ttk.Separator(frame, orient="horizontal")
        sep.pack(fill="x", pady=10)

        info = [
            ("Author", "Vhaloo"),
            ("License", "MIT"),
            ("Python", f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"),
            ("Platform", platform.platform()),
            ("GitHub", "github.com/vhaloo/LeapController"),
        ]
        for label, value in info:
            row = ttk.Frame(frame)
            row.pack(fill="x", pady=2)
            ttk.Label(row, text=f"{label}:", font=S.FONTS["body"], width=12, anchor="e").pack(side="left")
            ttk.Label(row, text=f"  {value}", font=S.FONTS["body"]).pack(side="left")

    # ------------------------------------------------------------------
    # Widget helpers
    # ------------------------------------------------------------------

    def _add_toggle(self, parent, label: str, key: str, description: str = "") -> None:
        """Add a checkbutton toggle with optional explanation."""
        frame = ttk.Frame(parent)
        frame.pack(fill="x", pady=6, anchor="w")
        
        var = tk.BooleanVar(value=bool(self._cfg.get(key, False)))
        self._vars[key] = var
        
        cb = ttk.Checkbutton(frame, text=label, variable=var)
        cb.pack(anchor="w")
        
        if description:
            desc = ttk.Label(frame, text=description, style="Secondary.TLabel", wraplength=520)
            desc.pack(anchor="w", padx=(24, 0), pady=(2, 0))

    def _add_slider(
        self, parent, label: str, key: str,
        from_: float, to: float, resolution: float,
        description: str = "",
    ) -> None:
        """Add a styled slider row with live value and explanation."""
        current = self._cfg.get(key, from_)
        var = tk.DoubleVar(value=current)
        self._vars[key] = var

        frame = ttk.Frame(parent)
        frame.pack(fill="x", pady=8)

        # Top line: label + value
        top = ttk.Frame(frame)
        top.pack(fill="x")
        
        ttk.Label(top, text=label, font=S.FONTS["body"]).pack(side="left")
        val_label = ttk.Label(top, text=f"{current:.3g}", width=8, anchor="e", font=S.FONTS["mono"], foreground=S.COLORS["accent"])
        val_label.pack(side="right")

        def on_change(*_):
            v = var.get()
            if resolution >= 1:
                v = round(v)
            else:
                v = round(v / resolution) * resolution
            val_label.configure(text=f"{v:.3g}")

        scale = ttk.Scale(
            frame, from_=from_, to=to, variable=var,
            orient="horizontal", command=on_change,
        )
        scale.pack(fill="x", pady=(3, 3))

        if description:
            desc = ttk.Label(frame, text=description, style="Secondary.TLabel", wraplength=520)
            desc.pack(anchor="w")

    def _add_dropdown(self, parent, label: str, key: str, values: list[str], description: str = "") -> None:
        """Add a labelled dropdown select with explanation."""
        frame = ttk.Frame(parent)
        frame.pack(fill="x", pady=8)

        top = ttk.Frame(frame)
        top.pack(fill="x")

        ttk.Label(top, text=label, font=S.FONTS["body"]).pack(side="left")
        
        var = tk.StringVar(value=self._cfg.get(key, values[0] if values else ""))
        self._vars[key] = var
        
        combo = ttk.Combobox(top, textvariable=var, values=values, state="readonly", width=18)
        combo.pack(side="right")

        if description:
            desc = ttk.Label(frame, text=description, style="Secondary.TLabel", wraplength=520)
            desc.pack(anchor="w", pady=(3, 0))

    def _create_scrollable_frame(self, nb: ttk.Notebook, tab_title: str) -> ttk.Frame:
        """Create a scrollable frame as a notebook tab, returns the inner frame."""
        outer = ttk.Frame(nb, padding=5)
        nb.add(outer, text=tab_title)

        canvas = tk.Canvas(outer, bg=S.COLORS["bg_medium"], highlightthickness=0)
        scrollbar = ttk.Scrollbar(outer, orient="vertical", command=canvas.yview)
        
        # Inner frame to hold content
        inner = ttk.Frame(canvas, padding=12)
        
        # Bind mousewheel scroll
        def _on_mousewheel(event):
            canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
        
        # Ensure scroll region is updated when size changes
        inner.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        
        # Draw window in canvas
        window_id = canvas.create_window((0, 0), window=inner, anchor="nw")
        
        # Make inner frame span the entire width of the canvas
        def _on_canvas_configure(event):
            canvas.itemconfig(window_id, width=event.width)
        canvas.bind("<Configure>", _on_canvas_configure)
        
        canvas.configure(yscrollcommand=scrollbar.set)
        
        # Mousewheel binding only when cursor enters the canvas area
        inner.bind("<Enter>", lambda e: canvas.bind_all("<MouseWheel>", _on_mousewheel))
        inner.bind("<Leave>", lambda e: canvas.unbind_all("<MouseWheel>"))

        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        
        return inner

    def _auto_adjust_sensitivity(self) -> None:
        """Calculate and set optimal X/Y sensitivity based on screen resolution."""
        try:
            from screeninfo import get_monitors
            monitors = get_monitors()
            if monitors:
                min_x = min(m.x for m in monitors)
                max_x = max(m.x + m.width for m in monitors)
                min_y = min(m.y for m in monitors)
                max_y = max(m.y + m.height for m in monitors)
                width = max_x - min_x
                height = max_y - min_y
            else:
                width = self._win.winfo_screenwidth()
                height = self._win.winfo_screenheight()
        except Exception:
            width = self._win.winfo_screenwidth()
            height = self._win.winfo_screenheight()

        if width <= 0 or height <= 0:
            width, height = 1920, 1080

        aspect_ratio = width / height
        base_aspect = 16.0 / 9.0

        # Optimal calculation: y remains at base comfort 1.5, x scales with wider aspect ratios
        opt_y = 1.5
        opt_x = 1.5 * (aspect_ratio / base_aspect)

        opt_x = max(0.5, min(5.0, round(opt_x, 2)))
        opt_y = max(0.5, min(5.0, round(opt_y, 2)))

        if "cursor.sensitivity_x" in self._vars:
            self._vars["cursor.sensitivity_x"].set(opt_x)
        if "cursor.sensitivity_y" in self._vars:
            self._vars["cursor.sensitivity_y"].set(opt_y)

        messagebox.showinfo(
            "Auto-Adjust Sensitivity",
            f"Detected virtual display size: {width}x{height} (Aspect Ratio: {aspect_ratio:.2f})\n\n"
            f"Auto-adjusted sensitivity:\n"
            f"  • Horizontal (X): {opt_x:.2f}\n"
            f"  • Vertical (Y): {opt_y:.2f}\n\n"
            f"Click 'Apply' to save these settings.",
            parent=self._win
        )

    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------

    def _apply_settings(self) -> None:
        """Write all variable values back to ConfigManager."""
        for key, var in self._vars.items():
            self._cfg.set(key, var.get())
        self._cfg.save()
        if self._on_save:
            self._on_save()
        logger.info("Settings applied")

    def _reset_defaults(self) -> None:
        """Reset all settings to defaults."""
        if messagebox.askyesno("Reset", "Reset all settings to defaults?", parent=self._win):
            self._cfg.reset_to_defaults()
            # Refresh UI
            for key, var in self._vars.items():
                val = self._cfg.get(key)
                if val is not None:
                    var.set(val)
            if self._on_save:
                self._on_save()

    def _refresh_profile_list(self) -> None:
        """Refresh the profile listbox."""
        self._profile_listbox.delete(0, "end")
        for name in self._profiles.list_profiles():
            self._profile_listbox.insert("end", name)

    def _selected_profile(self) -> Optional[str]:
        sel = self._profile_listbox.curselection()
        if not sel:
            messagebox.showinfo("Profile", "Select a profile first.", parent=self._win)
            return None
        return self._profile_listbox.get(sel[0])

    def _save_profile(self) -> None:
        from tkinter.simpledialog import askstring
        name = askstring("Save Profile", "Profile name:", parent=self._win)
        if name:
            self._apply_settings()
            self._profiles.save_profile(name, self._cfg.config)
            self._refresh_profile_list()

    def _load_profile(self) -> None:
        name = self._selected_profile()
        if name:
            data = self._profiles.load_profile(name)
            for key, var in self._vars.items():
                parts = key.split(".")
                val = data
                for p in parts:
                    if isinstance(val, dict):
                        val = val.get(p)
                    else:
                        val = None
                        break
                if val is not None:
                    var.set(val)
            self._apply_settings()

    def _delete_profile(self) -> None:
        name = self._selected_profile()
        if name and messagebox.askyesno("Delete", f"Delete profile '{name}'?", parent=self._win):
            self._profiles.delete_profile(name)
            self._refresh_profile_list()

    def _import_profile(self) -> None:
        path = filedialog.askopenfilename(
            title="Import Profile",
            filetypes=[("JSON", "*.json")],
            parent=self._win,
        )
        if path:
            name = self._profiles.import_profile(path)
            self._refresh_profile_list()
            messagebox.showinfo("Imported", f"Imported as '{name}'", parent=self._win)

    def _export_profile(self) -> None:
        name = self._selected_profile()
        if name:
            path = filedialog.asksaveasfilename(
                title="Export Profile",
                defaultextension=".json",
                filetypes=[("JSON", "*.json")],
                initialfile=f"{name}.json",
                parent=self._win,
            )
            if path:
                self._profiles.export_profile(name, path)

    # -- Logs ----------------------------------------------------------

    def _build_logs_tab(self, nb: ttk.Notebook) -> None:
        frame = ttk.Frame(nb, padding=10)
        nb.add(frame, text="Logs")

        text_frame = tk.Frame(frame, bg=S.COLORS["bg_dark"])
        text_frame.pack(fill="both", expand=True)

        scrollbar = ttk.Scrollbar(text_frame)
        scrollbar.pack(side="right", fill="y")

        self._log_text = tk.Text(
            text_frame,
            bg=S.COLORS["bg_input"],
            fg=S.COLORS["text_primary"],
            insertbackground=S.COLORS["text_primary"],
            selectbackground=S.COLORS["accent_dim"],
            selectforeground=S.COLORS["accent"],
            font=("Consolas", 9),
            relief="flat",
            borderwidth=1,
            highlightthickness=1,
            highlightcolor=S.COLORS["border_focus"],
            highlightbackground=S.COLORS["border"],
            yscrollcommand=scrollbar.set,
            state="disabled",
        )
        self._log_text.pack(side="left", fill="both", expand=True)
        scrollbar.config(command=self._log_text.yview)

        tb = tk.Frame(frame, bg=S.COLORS["bg_dark"])
        tb.pack(fill="x", pady=(5, 0))

        S.create_styled_button(tb, "Refresh Logs", self._load_log_file).pack(side="left", padx=(0, 5))
        S.create_styled_button(tb, "Clear Logs", self._clear_log_file, "warning").pack(side="left")

        nb.bind("<<NotebookTabChanged>>", self._on_tab_changed)

    def _on_tab_changed(self, event) -> None:
        nb = event.widget
        try:
            if nb.tab(nb.select(), "text") == "Logs":
                self._load_log_file()
        except Exception:
            pass

    def _load_log_file(self) -> None:
        try:
            log_file = self._cfg.config_dir.parent / "logs" / "leapcontroller.log"
            if log_file.exists():
                with open(log_file, "r", encoding="utf-8") as f:
                    content = f.read()
                self._log_text.config(state="normal")
                self._log_text.delete("1.0", tk.END)
                self._log_text.insert(tk.END, content)
                self._log_text.see(tk.END)
                self._log_text.config(state="disabled")
        except Exception as e:
            logger.error("Could not load log file: %s", e)

    def _clear_log_file(self) -> None:
        if messagebox.askyesno("Clear Logs", "Are you sure you want to clear the log file?", parent=self._win):
            try:
                log_file = self._cfg.config_dir.parent / "logs" / "leapcontroller.log"
                with open(log_file, "w", encoding="utf-8") as f:
                    f.write("")
                self._load_log_file()
            except Exception as e:
                logger.error("Could not clear log file: %s", e)
