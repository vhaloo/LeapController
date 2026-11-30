"""Application lifecycle and communication between the worker and Tk."""

from __future__ import annotations

import logging
import queue
import threading
import time
from pathlib import Path

from .audio import AudioFeedback
from .camera import CameraPreview
from .config_manager import ConfigManager
from .controller import LeapMouseController, WindowsMouse
from .gestures import GestureEngine
from .profiles import ProfileManager
from .session import TrackingStatus, watch_tracking
from .utils import display_rects, set_startup, setup_logging

logger = logging.getLogger("LeapController.app")


class LeapControllerApp:
    def __init__(self, config_dir: Path, args):
        self.args = args
        self.preview = args.preview
        self.practicing = args.preview or args.practice
        self.stop = threading.Event()
        self._request_camera = threading.Event()
        self.camera_frame: CameraPreview | None = None
        self._actions = queue.SimpleQueue()
        self._status = TrackingStatus()
        self._window = None
        self._overlay = None
        self._tray = None
        self._keys = None
        self._tray_thread = None
        self._worker = None
        self._last_tray = None
        self._hotkey_error = ""
        self._display_check = 0.0
        self._started = time.monotonic()
        self._tray_fallback_shown = False

        self.log_file = setup_logging(
            config_dir.parent / "logs", logging.DEBUG if args.verbose else logging.INFO,
        )
        self.config = ConfigManager(config_dir)
        self.config.load()
        self.profiles = ProfileManager(config_dir)
        self.audio = AudioFeedback(self.config.get("general.sound_feedback") and not args.no_sound and not self.preview)
        self.show_overlay = self.config.get("overlay.enabled") and not args.no_overlay and not self.preview
        self.controller = LeapMouseController(
            self.config, GestureEngine(self.config), self._handle_gesture,
            mouse=self._practice_mouse() if self.practicing else None,
            target_window=args.window if not self.practicing else None,
        )
        if self.practicing or args.paused:
            self.controller.set_enabled(self.practicing and not args.paused)
        self._start_with_windows = self.config.get("general.start_with_windows")
        self._keybinds = self.config.get("keybinds")
        self.config.on_change(self._settings_changed)

    @staticmethod
    def _practice_mouse():
        from .preview import PreviewMouse

        return PreviewMouse()

    def run(self) -> int:
        import tkinter as tk

        from .gui.settings import SettingsWindow
        from .overlay import HandOverlay
        from .tray import icon_image

        root = tk.Tk()
        root.withdraw()
        self._root = root
        # Tk retains only the image name. Keep the PhotoImage alive alongside the window.
        from PIL import ImageTk

        self._icon = ImageTk.PhotoImage(icon_image(True), master=root)
        root.iconphoto(True, self._icon)
        self._window = SettingsWindow(root, self)
        root.report_callback_exception = self._ui_error
        try:
            self._overlay = HandOverlay(root, self.config)
            if not (self.args.no_tray or self.preview):
                from .tray import TrayManager

                self._tray = TrayManager(self._actions.put)
                self._tray_thread = threading.Thread(target=self._tray.run, name="Tray", daemon=True)
                self._tray_thread.start()
            if not self.preview:
                self._start_hotkeys()
            self._worker = threading.Thread(target=self._track, name="Tracking", daemon=True)
            self._worker.start()
            minimized = self.args.minimized or self.config.get("general.start_minimized")
            if not minimized or self._tray is None:
                self._window.show()
            root.after(0, self._tick)
            root.mainloop()
            return 0
        finally:
            self.stop.set()
            self.controller.set_enabled(False)
            if self._keys is not None:
                self._keys.stop()
            if self._tray is not None:
                self._tray.stop()
            if self._worker is not None:
                self._worker.join(timeout=1.5)
            self.audio.close()
            root.destroy()

    def _track(self) -> None:
        if self.preview:
            from .preview import demo_frame

            self._status = TrackingStatus("preview", cameras=1, fps=60)
            started = time.monotonic()
            while not self.stop.wait(1 / 60):
                now = time.monotonic()
                self.controller.process_frame(demo_frame(now - started, self.config.get("cursor.preferred_hand")), now)
            return

        while not self.stop.is_set():
            try:
                watch_tracking(
                    self.stop, self._update_status, self.controller.process_frame,
                    self.controller.clear_frame, lambda: self.config.get("general.tracking_mode"),
                    wants_camera=self._request_camera.is_set, on_camera=self._update_camera,
                )
            except Exception as exc:
                logger.exception("Tracking worker recovered from a frame error")
                self.controller.clear_frame()
                self._status = TrackingStatus("runtime_error", detail=str(exc))
                self.stop.wait(1)

    def _update_camera(self, frame: CameraPreview | None) -> None:
        if frame is not None and self.camera_frame is None:
            logger.info("Infrared preview streaming at %dx%d", frame.image.width, frame.image.height)
        self.camera_frame = frame

    def _update_status(self, status: TrackingStatus) -> None:
        self._status = status

    def _handle_gesture(self, event: dict) -> None:
        if event.get("exit_requested"):
            if self.practicing:
                self._actions.put("practice-exit")
            else:
                self.stop.set()
        for key, play in (
            ("click", self.audio.play_click), ("drag_start", self.audio.play_drag_start),
            ("drag_end", self.audio.play_drag_end), ("mode_changed", self.audio.play_mode_change),
        ):
            if event.get(key):
                play()

    @staticmethod
    def _hotkey_spec(value: str) -> str:
        aliases = {"control": "ctrl", "esc": "esc", "win": "cmd"}
        return "+".join(
            part if len(part) == 1 or part.startswith("<") else f"<{aliases.get(part, part)}>"
            for term in value.casefold().split("+") if (part := term.strip())
        )

    def _start_hotkeys(self) -> None:
        from pynput.keyboard import GlobalHotKeys

        if self._keys is not None:
            self._keys.stop()
            self._keys = None
        bindings = {}
        try:
            for key, action in (("toggle_tracking", "tracking"), ("toggle_overlay", "overlay")):
                if value := self._keybinds.get(key):
                    spec = self._hotkey_spec(value)
                    if spec in bindings:
                        raise ValueError("Choose different shortcuts for tracking and overlay.")
                    bindings[spec] = lambda action=action: self._actions.put(action)
            if bindings:
                self._keys = GlobalHotKeys(bindings)
                self._keys.start()
            self._hotkey_error = ""
        except (ValueError, OSError) as exc:
            self._hotkey_error = f"Global shortcuts unavailable. {exc}"
            logger.warning("%s", self._hotkey_error)

    def _settings_changed(self) -> None:
        self.controller.refresh_displays()
        self.audio.set_enabled(self.config.get("general.sound_feedback") and not self.args.no_sound and not self.preview)
        self.show_overlay = self.config.get("overlay.enabled") and not self.args.no_overlay and not self.preview
        if self._overlay:
            self._overlay.configure()
        keys = self.config.get("keybinds")
        if keys != self._keybinds and not self.preview:
            self._keybinds = keys
            self._start_hotkeys()
        startup = self.config.get("general.start_with_windows")
        if startup != self._start_with_windows and not self.preview:
            try:
                set_startup(startup, self.config.config_dir, self.args.window)
                self._start_with_windows = startup
            except OSError as exc:
                logger.exception("Could not update Windows sign-in")
                if self._window is not None:
                    self._window.show_error(f"Windows sign-in registration failed. {exc}")

    def toggle_tracking(self) -> None:
        if self._window.calibrating:
            return
        enabled = not self.controller.is_enabled()
        self.controller.set_enabled(enabled)
        (self.audio.play_enable if enabled else self.audio.play_disable)()
        if self._tray and self.config.get("general.show_notifications") and not self._window.visible:
            self._tray.notify("Tracking resumed" if enabled else "Tracking paused")

    def toggle_overlay(self) -> None:
        self.show_overlay = not self.show_overlay

    def toggle_practice(self) -> None:
        if self.preview or self._window.calibrating:
            return
        if self.practicing:
            self.controller.switch_mouse(WindowsMouse(), self.args.window)
            self.practicing = False
        else:
            self.controller.switch_mouse(self._practice_mouse())
            self.practicing = True
            self.controller.set_enabled(True)

    def close_window(self) -> None:
        if self._tray and self._tray.ready:
            self._root.withdraw()
        else:
            self.stop.set()

    def _ui_error(self, kind, value, trace) -> None:
        self.controller.set_enabled(False)
        logger.error("UI callback failed", exc_info=(kind, value, trace))
        self._window.show_error("Tracking paused after an interface error. See Help → Open log.")

    def _tick(self) -> None:
        if not self.stop.is_set():
            self._root.after(33, self._tick)
        if self.stop.is_set():
            self._root.quit()
            return
        callbacks = {
            "open": self._window.show, "tracking": self.toggle_tracking, "overlay": self.toggle_overlay,
            "quit": self.stop.set, "practice-exit": lambda: self._window.show_error("Quit gesture recognized in practice."),
        }
        while not self._actions.empty():
            action = self._actions.get()
            try:
                callbacks[action]()
            except Exception:
                logger.exception("Could not handle the %s action", action)
        now = time.monotonic()
        if now >= self._display_check:
            self._display_check = now + 3
            if display_rects() != self.controller.mapper.displays:
                self.controller.refresh_displays()
                self._overlay.configure()
        status = self.controller.get_status()
        tray_status = (status["enabled"], self.show_overlay, self._status.label if status["enabled"] else "Paused")
        if self._tray and self._tray.ready and tray_status != self._last_tray:
            try:
                self._tray.update(*tray_status)
                self._last_tray = tray_status
            except Exception:
                logger.exception("Could not update tray icon")
        if (self._tray and not self._tray.ready and not self._tray_fallback_shown
                and now - self._started > 2 and not self._window.visible):
            self._tray_fallback_shown = True
            self._window.show()
        if self._window.wants_camera:
            self._request_camera.set()
        else:
            self._request_camera.clear()
        self._window.render(self._status, status, self._hotkey_error)
        self._overlay.render(self.show_overlay, status["hands"], status["action"] if status["enabled"] else "Paused")
