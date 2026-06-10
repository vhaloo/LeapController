"""
Utility functions for LeapController.

Provides helpers for SDK discovery, screen dimensions, logging setup,
service detection, Windows startup registration, and version info.
"""

from __future__ import annotations

import logging
import os
import subprocess
import sys
import winreg
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

__version__ = "0.0.2"


# ------------------------------------------------------------------
# LeapSDK discovery
# ------------------------------------------------------------------

_COMMON_SDK_PATHS = [
    # Steam Ultraleap Gemini (most likely for Gen-1 users)
    r"C:\Program Files (x86)\Steam\steamapps\common\Ultraleap Gemini\LeapSDK",
    r"C:\Program Files\Steam\steamapps\common\Ultraleap Gemini\LeapSDK",
    # Standard Ultraleap install
    r"C:\Program Files\Ultraleap\LeapSDK",
    r"C:\Program Files (x86)\Ultraleap\LeapSDK",
    # Legacy Leap Motion
    r"C:\Program Files\Leap Motion\LeapSDK",
    r"C:\Program Files (x86)\Leap Motion\LeapSDK",
    # Ultraleap Gemini Hand Tracking (standalone installer)
    r"C:\Program Files\Ultraleap\Gemini\LeapSDK",
]


def find_leap_sdk() -> Optional[str]:
    """Search common locations for the Ultraleap LeapSDK.

    Returns the first valid path found, or ``None``.
    Checks the ``LEAPSDK_INSTALL_LOCATION`` environment variable first.
    """
    # 1. Environment variable
    env_path = os.environ.get("LEAPSDK_INSTALL_LOCATION")
    if env_path and os.path.isdir(env_path):
        logger.debug("SDK from env: %s", env_path)
        return env_path

    # 2. Common install paths
    for p in _COMMON_SDK_PATHS:
        if os.path.isdir(p):
            logger.debug("SDK found: %s", p)
            return p

    # 3. Check Windows registry
    try:
        with winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE,
            r"SOFTWARE\Ultraleap\LeapSDK",
        ) as key:
            val, _ = winreg.QueryValueEx(key, "InstallDir")
            if val and os.path.isdir(val):
                logger.debug("SDK from registry: %s", val)
                return val
    except OSError:
        pass

    logger.warning("LeapSDK not found in any standard location")
    return None


# ------------------------------------------------------------------
# Screen dimensions
# ------------------------------------------------------------------

def get_screen_dimensions() -> tuple[int, int]:
    """Return (width, height) of the primary monitor.

    Falls back to 1920x1080 if screeninfo is not available.
    """
    try:
        from screeninfo import get_monitors

        monitors = get_monitors()
        if monitors:
            m = monitors[0]
            return m.width, m.height
    except ImportError:
        logger.debug("screeninfo not installed, using default resolution")
    except Exception as exc:
        logger.debug("Could not detect screen: %s", exc)

    return 1920, 1080


# ------------------------------------------------------------------
# Logging
# ------------------------------------------------------------------

def setup_logging(
    log_dir: str,
    level: int = logging.INFO,
    max_bytes: int = 5 * 1024 * 1024,
    backup_count: int = 3,
) -> logging.Logger:
    """Configure the root ``LeapController`` logger.

    Creates a rotating file handler in *log_dir* and attaches a
    concise console handler.

    Parameters
    ----------
    log_dir : str
        Directory where ``leapcontroller.log`` will be written.
    level : int
        Logging level (default ``INFO``).
    max_bytes : int
        Max log file size before rotation (default 5 MB).
    backup_count : int
        Number of rotated log files to keep.

    Returns
    -------
    logging.Logger
        The configured ``LeapController`` logger.
    """
    log_path = Path(log_dir)
    log_path.mkdir(parents=True, exist_ok=True)

    root_logger = logging.getLogger("LeapController")
    root_logger.setLevel(level)

    # File handler (rotating)
    fh = RotatingFileHandler(
        log_path / "leapcontroller.log",
        maxBytes=max_bytes,
        backupCount=backup_count,
        encoding="utf-8",
    )
    fh.setLevel(level)
    fh.setFormatter(
        logging.Formatter(
            "%(asctime)s [%(name)s] %(levelname)s: %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
    )
    root_logger.addHandler(fh)

    return root_logger


# ------------------------------------------------------------------
# Service detection
# ------------------------------------------------------------------

def is_leap_service_running() -> bool:
    """Check whether the Ultraleap Tracking Service is running on Windows."""
    try:
        result = subprocess.run(
            ["sc", "query", "LeapSvc"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        return "RUNNING" in result.stdout
    except Exception:
        pass

    # Fallback: look for the process
    try:
        result = subprocess.run(
            ["tasklist", "/FI", "IMAGENAME eq LeapSvc.exe"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        return "LeapSvc" in result.stdout
    except Exception:
        return False


# ------------------------------------------------------------------
# Windows startup
# ------------------------------------------------------------------

_STARTUP_KEY = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Run"
_STARTUP_NAME = "LeapController"


def add_to_startup(enable: bool, app_path: Optional[str] = None) -> bool:
    """Add or remove LeapController from Windows startup.

    Parameters
    ----------
    enable : bool
        ``True`` to add, ``False`` to remove.
    app_path : str, optional
        Full path to the launcher script.  Defaults to ``run_silent.pyw``
        in the project root.

    Returns
    -------
    bool
        ``True`` if the operation succeeded.
    """
    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, _STARTUP_KEY, 0, winreg.KEY_SET_VALUE
        ) as key:
            if enable:
                if app_path is None:
                    # Try to determine the path automatically
                    project_root = Path(__file__).resolve().parent.parent
                    app_path = str(project_root / "run_silent.pyw")
                cmd = f'pythonw "{app_path}"'
                winreg.SetValueEx(key, _STARTUP_NAME, 0, winreg.REG_SZ, cmd)
                logger.info("Added to Windows startup: %s", cmd)
            else:
                try:
                    winreg.DeleteValue(key, _STARTUP_NAME)
                    logger.info("Removed from Windows startup")
                except FileNotFoundError:
                    pass  # Already removed
        return True
    except OSError as exc:
        logger.error("Startup registry error: %s", exc)
        return False


# ------------------------------------------------------------------
# Misc
# ------------------------------------------------------------------

def get_app_version() -> str:
    """Return the application version string."""
    return __version__


def resource_path(relative_path: str) -> str:
    """Get the absolute path to a bundled resource.

    Handles both normal execution and PyInstaller one-file bundles.
    """
    # PyInstaller stores temp path in _MEIPASS
    base = getattr(sys, "_MEIPASS", None)
    if base:
        return os.path.join(base, relative_path)

    # Normal execution - relative to project root
    project_root = Path(__file__).resolve().parent.parent
    return str(project_root / relative_path)
