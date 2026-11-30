"""Launch LeapController or check the camera from a terminal."""

from __future__ import annotations

import argparse
import ctypes
import logging
import struct
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from . import __version__


def parse_args(argv: list[str] | None = None):
    parser = argparse.ArgumentParser(
        prog="leapcontroller", description="Touchless mouse control for Windows with Ultraleap.",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--preview", "--practice", dest="practice", action="store_true",
                      help="See live infrared video and try gestures with a virtual pointer.")
    mode.add_argument("--demo", dest="preview", action="store_true", help="Try simulated hands without a camera.")
    mode.add_argument("--doctor", action="store_true", help="Check the LeapC runtime, service and camera.")
    windows = parser.add_mutually_exclusive_group()
    windows.add_argument("--window", "-w", help="Send input only when the foreground title contains this text.")
    windows.add_argument("--all-windows", "-a", action="store_true", help="Allow input in all foreground windows (default).")
    parser.add_argument("--minimized", action="store_true", help="Start in the notification area.")
    parser.add_argument("--paused", action="store_true", help="Start with pointer input paused.")
    parser.add_argument("--no-tray", action="store_true", help="Run with a window and no notification area icon.")
    parser.add_argument("--no-overlay", action="store_true", help="Start without the floating hand overlay.")
    parser.add_argument("--no-sound", action="store_true", help="Mute gesture sounds.")
    parser.add_argument("--config", metavar="DIR", help="Use a custom folder for settings and profiles.")
    parser.add_argument("--verbose", "-v", action="store_true", help="Include debug information in logs.")
    parser.add_argument("--version", action="store_true", help="Show the application version.")
    return parser.parse_args(argv)


def _report(message: str, *, error: bool = False) -> None:
    stream = sys.stderr if error else sys.stdout
    if stream is not None:
        print(message, file=stream)
    elif sys.platform == "win32":
        ctypes.windll.user32.MessageBoxW(None, message, "LeapController", 0x10 if error else 0x40)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.version:
        _report(f"LeapController {__version__}")
        return 0
    if sys.platform != "win32" or struct.calcsize("P") != 8:
        _report("LeapController requires 64-bit Windows and 64-bit Python.", error=True)
        return 1

    from .utils import config_location, enable_dpi_awareness, single_instance

    if args.doctor:
        from .session import diagnose

        status = diagnose()
        text = (
            f"LeapController {__version__}\n{status.label}\n"
            f"Runtime: {status.runtime or 'Missing'}\n"
            f"Cameras: {status.cameras}\n"
            f"Tracking rate: {status.fps:.0f} Hz\n"
            f"Settings: {config_location(args.config)}\n\n{status.hint}"
        )
        _report(text)
        return 0 if status.state == "ready" else 1

    try:
        from .app import LeapControllerApp

        enable_dpi_awareness()
        if args.preview:
            with TemporaryDirectory(prefix="LeapController-preview-") as directory:
                try:
                    return LeapControllerApp(Path(directory) / "config", args).run()
                finally:
                    logging.shutdown()
        with single_instance() as available:
            if not available:
                _report("LeapController is already running. Open it from the notification area.", error=True)
                return 1
            return LeapControllerApp(config_location(args.config), args).run()
    except KeyboardInterrupt:
        return 0
    except Exception as exc:
        logging.getLogger("LeapController").exception("Startup failed")
        _report(f"LeapController could not start.\n\n{exc}", error=True)
        return 1


if __name__ == "__main__":
    sys.exit(main())
