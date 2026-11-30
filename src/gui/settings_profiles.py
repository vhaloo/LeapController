"""Profile and diagnostics panels."""

import os
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk

from ..config_manager import read_json
from . import styles as S

README_URL = "https://github.com/vhaloo/LeapController#readme"


class SettingsProfiles:
    def build_profiles(self):
        pane = ttk.Frame(self.tabs, padding=(18, 14))
        self.tabs.add(pane, text="Profiles")
        self._heading(pane, "Profiles", "Save named settings for different desks, screens or tasks.")
        self.profile_list = tk.Listbox(
            pane, bg=S.COLORS["surface"], fg=S.COLORS["text"], selectbackground=S.COLORS["active"],
            selectforeground=S.COLORS["text"], highlightthickness=1,
            highlightbackground=S.COLORS["border"], highlightcolor=S.COLORS["accent"],
            font=S.FONTS["body"], exportselection=False, height=7,
        )
        self.profile_list.pack(fill="both", expand=True, pady=(4, 12))
        self.profile_list.bind("<Double-Button-1>", lambda _: self._load_profile())
        self.profile_list.bind("<Return>", lambda _: self._load_profile())
        row = ttk.Frame(pane)
        row.pack(fill="x")
        for label, action in (
            ("Save as…", self._save_profile), ("Load", self._load_profile),
            ("Import…", self._import_profile), ("Export…", self._export_profile),
            ("Delete", self._delete_profile),
        ):
            ttk.Button(row, text=label, command=action).pack(side="left", padx=(0, 5))
        self._refresh_profiles()

    def _refresh_profiles(self, select=""):
        self.profile_list.delete(0, "end")
        for index, name in enumerate(self.app.profiles.list_profiles()):
            self.profile_list.insert("end", name)
            if name.casefold() == select.casefold():
                self.profile_list.selection_set(index)
                self.profile_list.see(index)

    def _selected_profile(self):
        indexes = self.profile_list.curselection()
        if indexes:
            return self.profile_list.get(indexes[0])
        self.show_error("Select a saved profile first.")
        return None

    def _save_profile(self):
        name = simpledialog.askstring("Save profile", "Profile name", parent=self.root)
        if name is None:
            return
        try:
            name = self.app.profiles.name_for(name)
            exists = any(old.casefold() == name.casefold() for old in self.app.profiles.list_profiles())
            if exists and not messagebox.askyesno("Replace profile", f"Replace “{name}”?", parent=self.root):
                return
            if not self.apply():
                return
            settings = self.config.config
            settings["profiles"]["active"] = name
            self.app.profiles.save_profile(name, settings)
            self.config.update({"profiles.active": name}, persist=True)
            self._refresh_profiles(name)
            self.notice.set(f"Saved profile “{name}”.")
        except (ValueError, OSError) as exc:
            self.show_error(str(exc))

    def _load_profile(self):
        if not (name := self._selected_profile()):
            return
        if self.pending() and not messagebox.askyesno(
            "Load profile", "Replace unapplied settings with this profile?", parent=self.root,
        ):
            return
        try:
            saved, issues = self.config.normalise(self.app.profiles.load_profile(name))
            if issues:
                raise ValueError("Check these profile settings before loading. " + ", ".join(issues))
            for key in ("enabled", "start_minimized", "start_with_windows"):
                saved["general"][key] = self.config.get(f"general.{key}")
            saved["keybinds"] = self.config.get("keybinds")
            saved["profiles"]["active"] = name
            self.config.replace(saved)
            self.sync_controls()
            self.notice.set(f"Loaded profile “{name}”.")
        except (ValueError, OSError) as exc:
            self.show_error(str(exc))

    def _import_profile(self):
        path = filedialog.askopenfilename(parent=self.root, filetypes=[("JSON profiles", "*.json")])
        if path:
            try:
                profile, issues = self.config.normalise(read_json(Path(path)))
                if issues:
                    raise ValueError("Check these profile settings before importing. " + ", ".join(issues))
                name = self.app.profiles.import_profile(path, profile)
                self._refresh_profiles(name)
                self.notice.set(f"Imported “{name}”. Choose Load to use it.")
            except (ValueError, OSError) as exc:
                self.show_error(str(exc))

    def _export_profile(self):
        if not (name := self._selected_profile()):
            return
        path = filedialog.asksaveasfilename(
            parent=self.root, initialfile=f"{name}.json", defaultextension=".json",
            filetypes=[("JSON profiles", "*.json")],
        )
        if path:
            try:
                self.app.profiles.export_profile(name, path)
                self.notice.set(f"Exported “{name}”.")
            except (ValueError, OSError) as exc:
                self.show_error(str(exc))

    def _delete_profile(self):
        name = self._selected_profile()
        if name and messagebox.askyesno("Delete profile", f"Delete “{name}”?", parent=self.root):
            try:
                self.app.profiles.delete_profile(name)
                if self.config.get("profiles.active").casefold() == name.casefold():
                    self.config.update({"profiles.active": "Default"}, persist=True)
                self._refresh_profiles()
                self.notice.set(f"Deleted “{name}”.")
            except (ValueError, OSError) as exc:
                self.show_error(str(exc))

    def build_help(self):
        pane = self._scroll_tab("Help")
        self._heading(pane, "Gestures")
        for pose, action in (
            ("One open hand", "Move the pointer. Either hand works."),
            ("Thumb + index", "Pinch and release to click. Repeat quickly to double-click."),
            ("Keep that pinch closed", "Hold to begin dragging, then open to release."),
            ("Thumb + middle finger", "Pinch and release to right-click."),
            ("Other hand in a fist", "Move your pointing hand up or down to scroll."),
            ("Two open hands", "Move them together to pan with the middle button."),
            ("Two fists", "Move them apart or together to zoom. Hold still to quit when enabled."),
        ):
            row = ttk.Frame(pane)
            row.pack(fill="x", pady=3)
            ttk.Label(row, text=pose, width=25).pack(side="left", anchor="n")
            ttk.Label(row, text=action, style="Secondary.TLabel", wraplength=365).pack(side="left", anchor="w")
        self._heading(pane, "Diagnostics")
        self.diagnostics = tk.StringVar()
        ttk.Label(pane, textvariable=self.diagnostics, style="Secondary.TLabel", wraplength=590).pack(anchor="w")
        actions = ttk.Frame(pane)
        actions.pack(fill="x", pady=8)
        for label, callback in (
            ("Read the guide", lambda: webbrowser.open(README_URL)),
            ("Settings folder", lambda: self._open_file(self.config.config_dir)),
            ("Open log", lambda: self._open_file(self.app.log_file)),
            ("Reset settings…", self._reset_settings),
        ):
            ttk.Button(actions, text=label, command=callback).pack(side="left", padx=(0, 5))
        self._bind_scroll_widgets(pane)

    def _open_file(self, path):
        try:
            if path == self.config.config_dir:
                path.mkdir(parents=True, exist_ok=True)
            os.startfile(path)
        except OSError as exc:
            self.show_error(str(exc))

    def _reset_settings(self):
        if messagebox.askyesno("Reset settings", "Reset current settings to defaults?", parent=self.root):
            try:
                self.config.reset_to_defaults()
                self.sync_controls()
                self.notice.set("Defaults restored.")
            except (ValueError, OSError) as exc:
                self.show_error(str(exc))
