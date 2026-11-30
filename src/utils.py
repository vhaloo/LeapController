"""Windows runtime discovery, display coordinates, and application paths."""

from __future__ import annotations

import ctypes
import logging
import os
import re
import subprocess
import sys
from contextlib import contextmanager
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import NamedTuple

from . import __version__

logger = logging.getLogger("LeapController.system")


class Rect(NamedTuple):
    x: int
    y: int
    width: int
    height: int

    def clamp(self, x: float, y: float) -> tuple[int, int]:
        return (min(self.x + self.width - 1, max(self.x, round(x))),
                min(self.y + self.height - 1, max(self.y, round(y))))


def app_home() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[1]


def config_location(explicit: str | None = None) -> Path:
    if explicit:
        return Path(explicit).expanduser().resolve()
    legacy = app_home() / "config"
    if (legacy / "user.json").is_file() or (legacy / "profiles").is_dir():
        return legacy
    return Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "LeapController" / "config"


def _runtime_locations():
    if override := os.environ.get("LEAPSDK_INSTALL_LOCATION"):
        yield Path(override.strip('"')).expanduser()
    if sys.platform == "win32":
        import winreg

        for service in ("UltraleapTracking", "LeapService"):
            try:
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, rf"SYSTEM\CurrentControlSet\Services\{service}") as key:
                    image, _ = winreg.QueryValueEx(key, "ImagePath")
                match = re.match(r'^\s*"?(.*?\.exe)(?:"|\s|$)', os.path.expandvars(image), re.I)
                if match:
                    executable = Path(match[1])
                    yield executable.parent.parent.parent / "LeapSDK"
                    yield executable.parent.parent / "LeapSDK"
                    yield executable.parent
            except OSError:
                continue
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Ultraleap\LeapSDK") as key:
                install, _ = winreg.QueryValueEx(key, "InstallDir")
            yield Path(install)
        except OSError:
            pass

    for location in ("ProgramW6432", "ProgramFiles", "ProgramFiles(x86)"):
        if parent := os.environ.get(location):
            root = Path(parent)
            yield root / "Ultraleap" / "LeapSDK"
            yield root / "Ultraleap" / "Gemini" / "LeapSDK"
            yield root / "Ultraleap" / "Hyperion" / "LeapSDK"
            yield root / "Steam" / "steamapps" / "common" / "Ultraleap Gemini" / "LeapSDK"


def find_leap_runtime() -> Path | None:
    """Find an absolute path to the explicit or installed LeapC library."""
    for root in dict.fromkeys(_runtime_locations()):
        candidates = (root,) if root.name.lower() == "leapc.dll" else (
            root / "lib" / "x64" / "LeapC.dll", root / "bin" / "LeapC.dll", root / "LeapC.dll",
        )
        for candidate in candidates:
            if candidate.is_absolute() and candidate.is_file():
                return candidate.resolve()
    return None


def find_leap_sdk() -> str | None:
    runtime = find_leap_runtime()
    if runtime is None:
        return None
    return str(runtime.parents[2] if runtime.parent.name == "x64" else runtime.parent)


def enable_dpi_awareness() -> None:
    if sys.platform == "win32":
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except (AttributeError, OSError):
            ctypes.windll.user32.SetProcessDPIAware()


def display_rects() -> list[Rect]:
    try:
        from screeninfo import get_monitors

        monitors = sorted(get_monitors(), key=lambda monitor: not monitor.is_primary)
        if monitors:
            return [Rect(m.x, m.y, m.width, m.height) for m in monitors]
    except Exception:
        logger.debug("Could not enumerate displays", exc_info=True)
    if sys.platform == "win32":
        metrics = ctypes.windll.user32.GetSystemMetrics
        return [Rect(0, 0, max(1, metrics(0)), max(1, metrics(1)))]
    return [Rect(0, 0, 1920, 1080)]


def get_screen_dimensions() -> tuple[int, int]:
    primary = display_rects()[0]
    return primary.width, primary.height


def combined_rect(rects: list[Rect]) -> Rect:
    x, y = min(r.x for r in rects), min(r.y for r in rects)
    return Rect(x, y, max(r.x + r.width for r in rects) - x, max(r.y + r.height for r in rects) - y)


def foreground_title() -> str:
    from ctypes import wintypes

    user32 = ctypes.windll.user32
    user32.GetForegroundWindow.restype = wintypes.HWND
    user32.GetWindowTextW.argtypes = (wintypes.HWND, wintypes.LPWSTR, ctypes.c_int)
    hwnd = user32.GetForegroundWindow()
    title = ctypes.create_unicode_buffer(512)
    user32.GetWindowTextW(hwnd, title, len(title))
    return title.value


def setup_logging(log_dir: Path, level: int = logging.INFO) -> Path:
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / "leapcontroller.log"
    app_logger = logging.getLogger("LeapController")
    app_logger.setLevel(level)
    app_logger.propagate = False
    for handler in list(app_logger.handlers):
        app_logger.removeHandler(handler)
        handler.close()
    formatter = logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s")
    file_handler = RotatingFileHandler(log_path, maxBytes=1_000_000, backupCount=2, encoding="utf-8")
    file_handler.setFormatter(formatter)
    app_logger.addHandler(file_handler)
    if sys.stderr is not None:
        console = logging.StreamHandler()
        console.setFormatter(formatter)
        app_logger.addHandler(console)
    return log_path


@contextmanager
def single_instance():
    """Prevent two controllers from driving the pointer in the same session."""
    from ctypes import wintypes

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateMutexW.argtypes = (ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR)
    kernel.CreateMutexW.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
    handle = kernel.CreateMutexW(None, False, r"Local\LeapController.Input")
    exists = ctypes.get_last_error() == 183
    if not handle:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        yield not exists
    finally:
        kernel.CloseHandle(handle)


def set_startup(enabled: bool, config_dir: Path, target_window: str | None = None) -> None:
    import winreg

    key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key_path) as key:
        if not enabled:
            try:
                winreg.DeleteValue(key, "LeapController")
            except FileNotFoundError:
                pass
            return
        executable = Path(sys.executable)
        command = [str(executable)]
        if not getattr(sys, "frozen", False):
            windowless = executable.with_name("pythonw.exe")
            executable = windowless if windowless.is_file() else executable
            script = app_home() / "run_silent.pyw"
            command = [str(executable), str(script)] if script.is_file() else [str(executable), "-m", "src.main"]
        command.extend(("--minimized", "--config", str(config_dir)))
        if target_window:
            command.extend(("--window", target_window))
        winreg.SetValueEx(key, "LeapController", 0, winreg.REG_SZ, subprocess.list2cmdline(command))


def get_app_version() -> str:
    return __version__
