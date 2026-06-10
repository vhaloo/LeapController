"""
LeapController Application Orchestrator
========================================

Central application class that creates, connects, and manages all components:
- LeapMouseController (hand tracking -> mouse input)
- GestureEngine (gesture detection)
- ConfigManager (persistent settings)
- ProfileManager (named profiles)
- HandOverlay (visual hand rendering)
- TrayManager (system tray icon)
- SettingsWindow (configuration GUI)
- AudioFeedback (sound effects)

This module is the heart of the application. It runs the Leap connection
on a background thread and orchestrates GUI/overlay on the main thread.
"""

import logging
import os
import sys
import threading
import time
from pathlib import Path
from typing import Optional

logger = logging.getLogger("LeapController.app")


class LeapControllerApp:
    """Main application class that wires all components together."""

    def __init__(self, project_root: str, start_minimized: bool = False):
        """
        Initialize the LeapController application.

        Args:
            project_root: Path to the LeapController project directory.
            start_minimized: If True, start minimized to system tray.
        """
        self.project_root = Path(project_root)
        self.config_dir = self.project_root / "config"
        self.log_dir = self.project_root / "logs"
        self.start_minimized = start_minimized

        # Ensure directories exist
        self.config_dir.mkdir(parents=True, exist_ok=True)
        self.log_dir.mkdir(parents=True, exist_ok=True)

        # Component references (initialized in setup())
        self.config_manager = None
        self.profile_manager = None
        self.gesture_engine = None
        self.controller = None
        self.overlay = None
        self.tray_manager = None
        self.settings_window = None
        self.audio = None

        # State
        self._running = False
        self._tracking_enabled = True
        self._leap_connection = None
        self._leap_thread = None
        self._overlay_thread = None
        self._tk_root = None

        # Exit event
        self._exit_event = threading.Event()

    def setup(self):
        """Initialize all components. Call before run()."""
        from .config_manager import ConfigManager
        from .profiles import ProfileManager
        from .gestures import GestureEngine
        from .controller import LeapMouseController
        from .audio import AudioFeedback
        from .utils import setup_logging, get_app_version

        # Set up logging
        setup_logging(str(self.log_dir))

        logger.info(f"Initializing LeapController v{get_app_version()}")
        logger.info("Project root: %s", self.project_root)

        # Configuration
        self.config_manager = ConfigManager(str(self.config_dir))
        self.config_manager.load()
        logger.info("Configuration loaded")

        # Profiles
        self.profile_manager = ProfileManager(str(self.config_dir))
        logger.info(
            "Profile manager ready (%d profiles)",
            len(self.profile_manager.list_profiles()),
        )

        # Audio feedback
        sound_enabled = self.config_manager.get("general.sound_feedback", True)
        self.audio = AudioFeedback(enabled=sound_enabled)

        # Gesture engine
        self.gesture_engine = GestureEngine(self.config_manager)
        logger.info("Gesture engine initialized")

        # Mouse controller
        self.controller = LeapMouseController(
            config=self.config_manager,
            gesture_engine=self.gesture_engine,
            on_hand_update=self._on_hand_update,
            on_status_change=self._on_status_change,
        )
        logger.info("Mouse controller initialized")

        # Register config change listener
        self.config_manager.on_change(self._on_config_change)

        # Apply start_minimized from config if not overridden
        if not self.start_minimized:
            self.start_minimized = self.config_manager.get(
                "general.start_minimized", False
            )

        logger.info("Setup complete")

    def _setup_gui_components(self):
        """Initialize GUI components (must be called from main/GUI thread)."""
        import tkinter as tk

        # Create hidden root window for tkinter
        self._tk_root = tk.Tk()
        self._tk_root.withdraw()
        self._tk_root.title("LeapController")

        # Overlay
        try:
            from .overlay import HandOverlay

            self.overlay = HandOverlay(self.config_manager, self._tk_root)
            self.overlay.initialize()
            logger.info("Hand overlay initialized")
        except Exception as e:
            logger.warning("Could not initialize overlay: %s", e)
            self.overlay = None

        # System tray
        try:
            from .tray import TrayManager

            self.tray_manager = TrayManager(
                callbacks={
                    "toggle_enabled": self.toggle_tracking,
                    "open_settings": self.open_settings,
                    "toggle_overlay": self.toggle_overlay,
                    "quit": self.quit,
                }
            )
            logger.info("System tray initialized")
        except Exception as e:
            logger.warning("Could not initialize system tray: %s", e)
            self.tray_manager = None

    def run(self):
        """
        Start the application. This is the main entry point.
        Blocks until the application exits.
        """
        self._running = True

        # Print startup banner to console
        self._print_banner()

        # Start Leap connection on background thread
        self._leap_thread = threading.Thread(
            target=self._run_leap_connection, daemon=True, name="LeapConnection"
        )
        self._leap_thread.start()

        # Run GUI on main thread (tkinter requires main thread)
        try:
            self._setup_gui_components()

            # Open settings window if not starting minimized so the user gets immediate visual feedback
            if not self.start_minimized:
                self.open_settings()

            # Start tray on background thread (must be after _setup_gui_components initializes it)
            if self.tray_manager:
                tray_thread = threading.Thread(
                    target=self._run_tray, daemon=True, name="TrayManager"
                )
                tray_thread.start()

            self._run_main_loop()
        except KeyboardInterrupt:
            logger.info("Keyboard interrupt received")
        except Exception as e:
            logger.error("Application error: %s", e, exc_info=True)
        finally:
            self.shutdown()

    def _run_leap_connection(self):
        """Run the Leap Motion connection loop (background thread)."""
        try:
            import leap
        except ImportError:
            logger.error(
                "Could not import 'leap' module. "
                "Make sure leapc-python-bindings are installed."
            )
            self._exit_event.set()
            return

        try:
            self._leap_connection = leap.Connection()
            self._leap_connection.add_listener(self.controller)

            logger.info("Opening Leap Motion connection...")
            with self._leap_connection.open():
                logger.info("Leap Motion connection opened")
                # Block until exit
                while not self._exit_event.is_set():
                    self._exit_event.wait(timeout=0.5)

        except Exception as e:
            logger.error("Leap connection error: %s", e, exc_info=True)
            print(f"\n[ERROR] Leap connection failed: {e}")
            print("Make sure:")
            print("  1. Ultraleap Tracking Service is running")
            print("  2. Leap Motion Controller is connected")

    def _run_tray(self):
        """Run the system tray icon (background thread)."""
        try:
            self.tray_manager.run()
        except Exception as e:
            logger.warning("Tray error: %s", e)

    def _run_main_loop(self):
        """Run the tkinter main loop with periodic updates."""
        if self._tk_root is None:
            # No GUI - just wait for exit
            self._exit_event.wait()
            return

        def check_exit():
            if self._exit_event.is_set():
                self._tk_root.quit()
                return
            self._tk_root.after(200, check_exit)

        self._tk_root.after(200, check_exit)

        try:
            self._tk_root.mainloop()
        except Exception:
            pass

    def _on_hand_update(self, hands_data: list):
        """Callback when hand tracking data is updated."""
        if self.overlay and self.overlay.is_visible():
            try:
                self.overlay.update_hands(hands_data)
            except Exception:
                pass  # Don't crash on overlay update errors

    def _on_status_change(self, status: dict):
        """Callback when controller status changes."""
        if "mode_changed" in status:
            mode = status.get("mode_changed", "")
            if self.audio:
                self.audio.play_mode_change()
            logger.info("Mode changed to: %s", mode)

        if status.get("exit_requested"):
            logger.info("Exit gesture detected")
            self.quit()

        if status.get("connected"):
            logger.info("Leap Motion device connected")
            if self.audio:
                self.audio.play_enable()

        if status.get("click"):
            if self.audio:
                self.audio.play_click()

        if status.get("drag_start"):
            if self.audio:
                self.audio.play_drag_start()

        if status.get("drag_end"):
            if self.audio:
                self.audio.play_drag_end()

    def _on_config_change(self):
        """Callback when configuration changes."""
        logger.info("Configuration changed, updating components")

        # Update audio
        if self.audio:
            self.audio.set_enabled(
                self.config_manager.get("general.sound_feedback", True)
            )

        # Update gesture engine
        if self.gesture_engine:
            self.gesture_engine.reload_config()

        # Update overlay
        if self.overlay:
            show = self.config_manager.get("overlay.enabled", True)
            if show and not self.overlay.is_visible():
                self.overlay.show()
            elif not show and self.overlay.is_visible():
                self.overlay.hide()

    def toggle_tracking(self):
        """Toggle hand tracking on/off."""
        if self.controller:
            enabled = not self.controller.is_enabled()
            self.controller.set_enabled(enabled)
            self._tracking_enabled = enabled

            if self.tray_manager:
                self.tray_manager.update_icon(enabled)

            if self.audio:
                if enabled:
                    self.audio.play_enable()
                else:
                    self.audio.play_disable()

            status = "enabled" if enabled else "disabled"
            logger.info("Tracking %s", status)
            print(f"  [Tracking {status}]")

    def toggle_overlay(self):
        """Toggle the hand visualization overlay."""
        if self.overlay:
            self.overlay.toggle()
            visible = self.overlay.is_visible()
            self.config_manager.set("overlay.enabled", visible)
            logger.info("Overlay %s", "shown" if visible else "hidden")

    def open_settings(self):
        """Open the settings window."""
        try:
            if self._tk_root is None:
                return

            from .gui.settings import SettingsWindow

            if self.settings_window is None:
                self.settings_window = SettingsWindow(
                    parent_root=self._tk_root,
                    config_manager=self.config_manager,
                    profile_manager=self.profile_manager,
                    on_save_callback=self._on_settings_saved,
                )

            # Schedule on main thread
            self._tk_root.after(0, self.settings_window.show)
        except Exception as e:
            logger.error("Could not open settings: %s", e)

    def _on_settings_saved(self):
        """Called when settings are saved from the GUI."""
        self.config_manager.save()
        self.config_manager.notify_change()
        logger.info("Settings saved")

    def quit(self):
        """Gracefully shut down the application."""
        logger.info("Quit requested")
        self._exit_event.set()

    def shutdown(self):
        """Clean up all resources."""
        logger.info("Shutting down...")
        self._running = False
        self._exit_event.set()

        # Release mouse buttons
        if self.controller:
            try:
                self.controller.release_all()
            except Exception:
                pass

        # Stop tray
        if self.tray_manager:
            try:
                self.tray_manager.stop()
            except Exception:
                pass

        # Stop overlay
        if self.overlay:
            try:
                self.overlay.stop()
            except Exception:
                pass

        # Destroy tk root
        if self._tk_root:
            try:
                self._tk_root.quit()
                self._tk_root.destroy()
            except Exception:
                pass

        # Save config
        if self.config_manager:
            try:
                self.config_manager.save()
            except Exception:
                pass

        logger.info("Shutdown complete")
        print("\n[LeapController shut down]")

    def _print_banner(self):
        """Print startup banner to console."""
        from .utils import get_app_version
        print()
        print("=" * 62)
        print(f"  LeapController v{get_app_version()}")
        print("  Gesture-Based Mouse Controller for Leap Motion")
        print("=" * 62)
        print()
        print(f"  Config:  {self.config_dir}")
        print(f"  Logs:    {self.log_dir}")
        print()
        print("-" * 62)
        print("  CONTROLS:")
        print("-" * 62)
        print("  RIGHT HAND ONLY:")
        print("    Move hand            -> Move cursor")
        print("    Quick pinch          -> Click")
        print("    Double-pinch         -> Double-click")
        print("    Pinch and hold       -> Drag")
        print()
        print("  TWO HANDS:")
        print("    Left fist + R open   -> Scroll (move right hand)")
        print("    Both hands open      -> Pan (move both hands)")
        print("    Both fists           -> Zoom (spread / contract)")
        print("    Both fists (hold)    -> EXIT PROGRAM")
        print()
        print("  HOTKEYS:")
        print("    Ctrl+Alt+L           -> Toggle tracking on/off")
        print("    Ctrl+Alt+O           -> Toggle overlay")
        print("-" * 62)
        print()
        print("  Waiting for Leap Motion device...")
        print("  (Right-click tray icon for menu)")
        print()
